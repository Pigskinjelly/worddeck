# -*- coding: utf-8 -*-
"""自定义词库：独立存储、Excel 导入、拼写校验与在线补全。

设计原则
  · 与默认词库完全隔离：单词、每日进度、复习统计都存自己的文件
    （%APPDATA%\\WordDeck\\custom.json），不写 dictionary.db，也不碰 worddeck.json 的 days。
  · 导入先校验、后提交：任何无法识别或疑似拼错的词都会让整批导入中止，
    用户改完表格重新导入即可，不会留下半截数据。
  · 词库中已有的词直接用本地释义；没有的词联网取音标与中文释义后补全。

本模块只做数据与网络，不依赖 tkinter。
"""

import csv
import difflib
import io
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
import xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta
from pathlib import Path

import dictionary as dic

CONFIG_DIR = dic.CONFIG_DIR
CUSTOM_FILE = CONFIG_DIR / "custom.json"

CACHE_DAYS = 30
FAIL_CACHE_HOURS = 12
TIMEOUT = 6
UA = "WordDeck/1.7 (+custom vocabulary)"

MAX_WORD_LEN = 40
WORD_SHAPE = re.compile(r"^[A-Za-z][A-Za-z'\- ]*$")
SPACE_RE = re.compile(r"\s+")
HEADER_WORDS = {"word", "words", "单词", "词汇", "英文", "english", "vocabulary", "spelling"}

NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
REL_NS = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
PKG_REL_NS = "{http://schemas.openxmlformats.org/package/2006/relationships}"


# ---------------------------------------------------------------- 存储

def empty_store():
    return {
        "version": 1,
        "words": [],          # [{w, ipa, cn, src, added}]
        "days": {},           # {date: {words, count, goal}}
        "learned": {},        # {word: n}
        "review": {},         # {sessions, questions, correct, last}
        "goal": 20,
        "cache": {},          # 校验结果缓存
        "imported_at": "",
    }


def load_store():
    """读取自定义词库；文件损坏时备份重建，保证主程序总能启动。"""
    store = empty_store()
    if CUSTOM_FILE.exists():
        try:
            data = json.loads(CUSTOM_FILE.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                store.update({k: v for k, v in data.items() if k in store})
        except Exception:
            try:
                CUSTOM_FILE.replace(CUSTOM_FILE.with_name("custom.broken.json"))
            except Exception:
                pass
    _normalize_store(store)
    return store


def _normalize_store(store):
    if not isinstance(store.get("words"), list):
        store["words"] = []
    clean = []
    seen = set()
    for item in store["words"]:
        if not isinstance(item, dict):
            continue
        word = str(item.get("w") or "").strip()
        key = word.lower()
        if not word or key in seen:
            continue
        seen.add(key)
        clean.append({
            "w": word,
            "ipa": str(item.get("ipa") or ""),
            "cn": str(item.get("cn") or ""),
            "src": str(item.get("src") or "custom"),
            "added": str(item.get("added") or ""),
        })
    store["words"] = clean
    for key in ("days", "learned", "review", "cache"):
        if not isinstance(store.get(key), dict):
            store[key] = {}
    try:
        store["goal"] = max(1, min(500, int(store.get("goal") or 20)))
    except Exception:
        store["goal"] = 20


def save_store(store):
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    tmp = CUSTOM_FILE.with_name(CUSTOM_FILE.name + ".tmp")
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(store, fh, ensure_ascii=False, indent=1)
    os.replace(tmp, CUSTOM_FILE)


def index(store):
    return {str(e.get("w", "")).lower(): e for e in store.get("words") or [] if e.get("w")}


def find(store, word):
    return index(store).get(str(word or "").strip().lower())


def add_entries(store, entries):
    """按小写去重加入词库，返回实际新增数量。"""
    have = index(store)
    added = 0
    today = date.today().isoformat()
    for entry in entries:
        word = str(entry.get("w") or "").strip()
        key = word.lower()
        if not word or key in have:
            continue
        item = {
            "w": word,
            "ipa": str(entry.get("ipa") or ""),
            "cn": str(entry.get("cn") or ""),
            "src": str(entry.get("src") or "custom"),
            "added": str(entry.get("added") or today),
        }
        store["words"].append(item)
        have[key] = item
        added += 1
    if added:
        store["imported_at"] = datetime.now().strftime("%Y-%m-%d %H:%M")
    return added


def remove_word(store, word):
    key = str(word or "").strip().lower()
    before = len(store.get("words") or [])
    store["words"] = [e for e in store.get("words") or []
                      if str(e.get("w", "")).lower() != key]
    store.get("learned", {}).pop(word, None)
    return before - len(store["words"])


def clear_store(store):
    """清空词库与进度，保留每日目标。"""
    goal = store.get("goal", 20)
    store.clear()
    store.update(empty_store())
    store["goal"] = goal


# ---------------------------------------------------------------- 文本处理

def normalize_word(raw):
    text = str(raw or "")
    text = (text.replace("\u3000", " ").replace("’", "'").replace("‘", "'")
            .replace("－", "-").replace("—", "-"))
    text = SPACE_RE.sub(" ", text).strip()
    text = text.strip(" ,，;；.。:：、")
    return text


def shape_error(word):
    """检查拼写形态，返回错误说明或空串。"""
    if not word:
        return "空单词"
    if len(word) > MAX_WORD_LEN:
        return f"太长了（{len(word)} 个字符，上限 {MAX_WORD_LEN}）"
    if not WORD_SHAPE.fullmatch(word):
        bad = "".join(sorted({ch for ch in word if not re.match(r"[A-Za-z'\- ]", ch)}))
        if bad:
            return f"含有不支持的字符「{bad}」"
        return "只能包含英文字母、空格、连字符或撇号"
    if word.count(" ") > 3:
        return "词组太长了（最多 4 个单词）"
    return ""


def clean_cn(text):
    """压平释义、去掉标签、截断过长内容。"""
    text = re.sub(r"<[^<>]{1,16}>", "", str(text or ""))
    text = text.replace("\\n", " ").replace("\n", " ")
    text = SPACE_RE.sub(" ", text).strip()
    parts = [p.strip() for p in re.split(r"[；;]", text) if p.strip()]
    out = "；".join(parts[:3]) if parts else text
    if len(out) > 86:
        out = out[:85].rstrip("，,；;、 ") + "…"
    return out


def _clean_phone(phone):
    phone = str(phone or "").strip()
    if not phone:
        return ""
    phone = phone.strip("/")
    return f"/{phone}/" if phone else ""


# ---------------------------------------------------------------- 读表格

def read_word_file(path):
    """读取单词列，返回 {"words": [...], "source": "...", "rows": n}。"""
    suffix = Path(path).suffix.lower()
    if suffix == ".xls":
        raise ValueError("不支持旧版 .xls，请在 Excel 里另存为 .xlsx 后再导入")
    if suffix in (".xlsx", ".xlsm"):
        words, source, rows = _read_xlsx(path)
    elif suffix in (".csv", ".txt", ".tsv"):
        words, source, rows = _read_text(path, suffix)
    else:
        try:
            words, source, rows = _read_xlsx(path)
        except Exception:
            words, source, rows = _read_text(path, ".txt")
    if not words:
        raise ValueError("表格里没有读到单词，请确认第一列是单词、且没有多余的表头")
    return {"words": words, "source": source, "rows": rows}


def _col_index(ref):
    letters = re.match(r"([A-Z]+)", ref or "A")
    if not letters:
        return 0
    idx = 0
    for ch in letters.group(1):
        idx = idx * 26 + (ord(ch) - 64)
    return max(0, idx - 1)


def _sheet_path(zf, names):
    """定位第一个工作表（按 workbook.xml + rels，失败则退回 sheet1.xml）。"""
    try:
        wb = ET.fromstring(zf.read("xl/workbook.xml"))
        sheet = wb.find(f"{NS}sheets/{NS}sheet")
        rid = sheet.get(f"{REL_NS}id") if sheet is not None else None
        if rid:
            rels = ET.fromstring(zf.read("xl/_rels/workbook.xml.rels"))
            for rel in rels.iter(f"{PKG_REL_NS}Relationship"):
                if rel.get("Id") == rid:
                    target = (rel.get("Target") or "").lstrip("/")
                    if not target.startswith("xl/"):
                        target = "xl/" + target
                    if target in names:
                        return target, sheet.get("name") or "Sheet1"
    except Exception:
        pass
    for candidate in ("xl/worksheets/sheet1.xml", "xl/worksheets/sheet2.xml"):
        if candidate in names:
            return candidate, "Sheet1"
    raise ValueError("这个 Excel 里没有找到工作表")


def _read_xlsx(path):
    with zipfile.ZipFile(path) as zf:
        names = set(zf.namelist())
        shared = []
        if "xl/sharedStrings.xml" in names:
            root = ET.fromstring(zf.read("xl/sharedStrings.xml"))
            for si in root.iter(f"{NS}si"):
                shared.append("".join(t.text or "" for t in si.iter(f"{NS}t")))
        sheet_file, sheet_name = _sheet_path(zf, names)
        root = ET.fromstring(zf.read(sheet_file))

        rows = []
        for row in root.iter(f"{NS}row"):
            cells = {}
            for cell in row.findall(f"{NS}c"):
                kind = cell.get("t")
                value = cell.find(f"{NS}v")
                inline = cell.find(f"{NS}is")
                if kind == "s" and value is not None:
                    try:
                        text = shared[int(value.text)]
                    except (ValueError, IndexError, TypeError):
                        text = ""
                elif kind == "inlineStr" and inline is not None:
                    text = "".join(t.text or "" for t in inline.iter(f"{NS}t"))
                elif value is not None:
                    text = value.text or ""
                else:
                    text = ""
                text = normalize_word(text)
                if text:
                    cells[_col_index(cell.get("r"))] = text
            if cells:
                rows.append(cells)

    if not rows:
        return [], sheet_name, 0
    counts = {}
    for row in rows:
        for col in row:
            counts[col] = counts.get(col, 0) + 1
    if not counts:
        return [], sheet_name, 0

    # 优先挑“看起来像英文单词”的那一列，避免备注 / 序号列因为非空更多被选中
    def score(col):
        vals = [row[col] for row in rows if row.get(col)]
        uniq = {v.lower() for v in vals if WORD_SHAPE.fullmatch(v)}
        bonus = 50 if vals and vals[0].lower() in HEADER_WORDS else 0
        return (bonus + len(uniq) * 10 + min(len(vals), 20), len(uniq))

    col = max(counts, key=lambda c: (score(c), -c))
    if score(col)[1] == 0:
        raise ValueError("选中的列里没有英文单词，请把单词放在单独一列")
    words = [row[col] for row in rows if row.get(col)]
    if words and words[0].lower() in HEADER_WORDS:
        words = words[1:]
    letter = chr(65 + col) if col < 26 else f"列{col + 1}"
    return words, f"{sheet_name}!{letter} 列", len(rows)


def _read_text(path, suffix):
    raw = Path(path).read_bytes()
    text = ""
    for enc in ("utf-8-sig", "gbk", "utf-16"):
        try:
            text = raw.decode(enc)
            break
        except Exception:
            continue
    if not text:
        raise ValueError("文件编码无法识别，请另存为 UTF-8 或 .xlsx")
    rows = []
    if suffix in (".csv", ".tsv"):
        try:
            dialect = csv.Sniffer().sniff(text[:4096], delimiters=",;\t")
        except Exception:
            dialect = csv.excel
        for row in csv.reader(io.StringIO(text), dialect):
            if row and normalize_word(row[0]):
                rows.append({0: normalize_word(row[0])})
    else:
        for line in text.splitlines():
            line = normalize_word(line)
            if not line:
                continue
            first = re.split(r"[\t,，;；|]+|\s{2,}", line, maxsplit=1)[0]
            rows.append({0: normalize_word(first)})
    if not rows:
        return [], "文本", 0
    words = [r[0] for r in rows]
    if words and words[0].lower() in HEADER_WORDS:
        words = words[1:]
    return words, "第一列", len(rows)


# ---------------------------------------------------------------- 在线查询

def _http_json(url, timeout=TIMEOUT):
    req = urllib.request.Request(url, headers={"User-Agent": UA,
                                               "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8", "replace")), ""
    except urllib.error.HTTPError as exc:
        return None, "404" if exc.code == 404 else f"HTTP {exc.code}"
    except Exception:
        return None, "NET"


def _ec_words(data):
    return ((data.get("ec") or {}).get("word") or []) if isinstance(data, dict) else []


def _ec_cn(data):
    for item in _ec_words(data):
        parts = []
        for block in item.get("trs") or []:
            for tr in block.get("tr") or []:
                value = (tr.get("l") or {}).get("i")
                if isinstance(value, list):
                    parts.extend(str(v).strip() for v in value if str(v).strip())
                elif isinstance(value, str) and value.strip():
                    parts.append(value.strip())
        if parts:
            return clean_cn("；".join(parts))
    return ""


def _ec_phone(data):
    for item in _ec_words(data):
        phone = _clean_phone(item.get("usphone") or item.get("ukphone"))
        if phone:
            return phone
    for item in ((data.get("simple") or {}).get("word") or []):
        phone = _clean_phone(item.get("usphone") or item.get("ukphone"))
        if phone:
            return phone
    return ""


def _typos(data):
    out = []
    for item in ((data.get("typos") or {}).get("typo") or []):
        word = str(item.get("word") or "").strip()
        if not word:
            continue
        out.append({"w": word, "cn": clean_cn(item.get("trans") or "")})
    return out


def _suggest_cn(word):
    url = ("https://dict.youdao.com/suggest?num=5&ver=3.0&doctype=json"
           "&cache=false&le=en&q=" + urllib.parse.quote(word))
    data, _ = _http_json(url)
    if not data:
        return ""
    for item in ((data.get("data") or {}).get("entries") or []):
        if str(item.get("entry") or "").strip().lower() == word.lower():
            return clean_cn(item.get("explain") or "")
    return ""


def _dictionaryapi(word):
    """英文释义兜底：返回 ({"ipa", "def"} 或 None, 错误码)。"""
    url = ("https://api.dictionaryapi.dev/api/v2/entries/en/"
           + urllib.parse.quote(word))
    data, err = _http_json(url)
    if not isinstance(data, list) or not data:
        return None, err or "404"
    entry = data[0] if isinstance(data[0], dict) else {}
    ipa = _clean_phone(entry.get("phonetic"))
    if not ipa:
        for item in entry.get("phonetics") or []:
            ipa = _clean_phone(item.get("text"))
            if ipa:
                break
    meaning = ""
    for block in entry.get("meanings") or []:
        for item in block.get("definitions") or []:
            if item.get("definition"):
                meaning = str(item["definition"])
                break
        if meaning:
            break
    if not meaning:
        return None, "404"
    return {"ipa": ipa, "def": meaning}, ""


def online_lookup(word):
    """联网查词。返回 {ok, ipa, cn, suggest, kind, err}。"""
    result = {"ok": False, "ipa": "", "cn": "", "suggest": [], "kind": "", "err": ""}
    data, err = _http_json("https://dict.youdao.com/jsonapi?q="
                           + urllib.parse.quote(word))
    if data:
        cn = _ec_cn(data)
        typos = _typos(data)
        if typos:
            # 有道对拼错词有时也会给一条残破释义（如 recieve → 奉）。
            # 释义足够完整就认作生词，只有一两个字则按拼写错误处理。
            if cn and len(cn) >= 6:
                result.update(ok=True, cn=cn, ipa=_ec_phone(data))
                return result
            result.update(kind="spelling", suggest=typos)
            return result
        if cn:
            result.update(ok=True, cn=cn, ipa=_ec_phone(data), kind="")
            return result
        simple = (data.get("simple") or {}).get("word") or []
        if simple:
            phrase = str(simple[0].get("return-phrase") or "").strip().lower()
            if phrase == word.lower():
                cn = _suggest_cn(word)
                ipa = _ec_phone(data)
                if not cn:
                    fallback, _fe = _dictionaryapi(word)
                    if fallback:
                        cn = "英 " + clean_cn(fallback["def"])
                        ipa = ipa or fallback["ipa"]
                if cn:
                    result.update(ok=True, cn=cn, ipa=ipa)
                    return result
    else:
        result["err"] = err

    # 有道没结果 / 网络失败时，用 dictionaryapi 兜底
    fallback, _ferr = _dictionaryapi(word)
    if fallback:
        result.update(ok=True, ipa=fallback["ipa"],
                      cn="英 " + clean_cn(fallback["def"]), kind="")
        return result
    if not data:
        result["err"] = err or "NET"
    return result


# ---------------------------------------------------------------- 拼写建议

def local_suggestions(word, limit=3):
    """在本地词库里找形近词；常用词优先（同一相似度时词频高的排前面）。"""
    key = word.lower()
    if len(key) < 3:
        return []
    lo, hi = max(2, len(key) - 2), len(key) + 2
    try:
        conn = dic._connect()
        try:
            rows = conn.execute(
                "SELECT w, frq FROM words WHERE (w LIKE ? OR (frq > 0 AND frq <= 20000))"
                " AND length(w) BETWEEN ? AND ?",
                (key[0] + "%", lo, hi)).fetchall()
        finally:
            conn.close()
    except Exception:
        return []

    scored = []
    for raw, frq in rows:
        cand = str(raw or "").lower()
        if not cand or cand == key:
            continue
        ratio = difflib.SequenceMatcher(None, key, cand).ratio()
        if ratio < (0.8 if len(key) <= 4 else 0.7):
            continue
        bonus = 0.06 if frq and frq <= 20000 else 0.0
        scored.append((ratio + bonus, -int(frq or 10 ** 9), cand))
    scored.sort(reverse=True)
    out = []
    for _score, _frq, cand in scored:
        if cand in out:
            continue
        out.append(cand)
        if len(out) >= limit:
            break
    return out


def _suggestion_list(word, online_suggest):
    """合并在线纠错与本地形近词，本地词优先。"""
    out = []
    seen = set()
    for cand in local_suggestions(word):
        key = cand.lower()
        if key in seen:
            continue
        seen.add(key)
        entry = dic.lookup(cand) or {}
        out.append({"w": cand, "cn": clean_cn(entry.get("cn") or "")})
    for item in online_suggest or []:
        cand = str(item.get("w") or "").strip()
        key = cand.lower()
        if not cand or key in seen:
            continue
        if not cand[0].isalpha() or not WORD_SHAPE.fullmatch(cand):
            continue
        # 在线纠错里常混进人名地名（Meinberg / Rizzo），本地查不到就不推荐
        if cand[0].isupper() and not dic.lookup(cand):
            continue
        seen.add(key)
        out.append({"w": cand, "cn": clean_cn(item.get("cn") or "")})
    return out[:3]


# ---------------------------------------------------------------- 校验

def _cache_get(cache, key):
    item = cache.get(key)
    if not isinstance(item, dict):
        return None
    ts = item.get("ts", 0)
    if item.get("ok"):
        if time.time() - ts > CACHE_DAYS * 86400:
            return None
    elif time.time() - ts > FAIL_CACHE_HOURS * 3600:
        return None
    return item


def _cache_put(cache, key, payload):
    payload = dict(payload)
    payload["ts"] = time.time()
    cache[key] = payload
    if len(cache) > 4000:                 # 控制文件体积
        for old in sorted(cache, key=lambda k: cache[k].get("ts", 0))[:1000]:
            cache.pop(old, None)


def validate_words(raw_words, store, progress=None, online=True):
    """校验整批单词，不修改词库（只写校验缓存）。

    返回 {"entries": [...], "duplicates": [...], "errors": [...],
          "online_added": n, "source": {...}}
    """
    entries, duplicates, errors = [], [], []
    have = index(store)
    cache = store.setdefault("cache", {})
    seen = set()
    total = len(raw_words)
    online_added = 0

    for pos, raw in enumerate(raw_words, 1):
        word = normalize_word(raw)
        if progress:
            try:
                progress(pos, total, word)
            except Exception:
                pass
        if not word:
            continue
        key = word.lower()
        if key in seen:
            continue
        seen.add(key)

        if key in have:
            duplicates.append(word)
            continue

        shape = shape_error(word)
        if shape:
            errors.append({"word": word, "kind": "format", "reason": shape,
                           "suggest": []})
            continue

        local = dic.lookup(word)
        if local and (local.get("cn") or "").strip():
            entries.append({"w": local["w"], "ipa": local.get("ipa", ""),
                            "cn": clean_cn(local.get("cn", "")), "src": "local"})
            continue

        cached = _cache_get(cache, key)
        if cached is not None:
            if cached.get("ok"):
                entries.append({"w": word, "ipa": cached.get("ipa", ""),
                                "cn": cached.get("cn", ""), "src": "online"})
                continue
            if cached.get("kind") == "spelling":
                errors.append({"word": word, "kind": "spelling",
                               "reason": "疑似拼写错误",
                               "suggest": _suggestion_list(
                                   word, cached.get("suggest") or [])})
                continue

        if not online:
            errors.append({"word": word, "kind": "offline",
                           "reason": "离线模式下无法校验这个词", "suggest": []})
            continue

        result = online_lookup(word)
        if result.get("ok"):
            entries.append({"w": word, "ipa": result.get("ipa", ""),
                            "cn": result.get("cn", ""), "src": "online"})
            _cache_put(cache, key, {"ok": 1, "ipa": result.get("ipa", ""),
                                    "cn": result.get("cn", "")})
            online_added += 1
            continue

        suggestions = _suggestion_list(word, result.get("suggest") or [])
        if result.get("kind") == "spelling" or suggestions:
            errors.append({"word": word, "kind": "spelling",
                           "reason": "疑似拼写错误", "suggest": suggestions})
            _cache_put(cache, key, {"ok": 0, "kind": "spelling",
                                    "suggest": result.get("suggest") or []})
            continue

        if result.get("err") == "NET":
            errors.append({"word": word, "kind": "offline",
                           "reason": "网络不可用，无法校验这个词", "suggest": []})
        else:
            errors.append({"word": word, "kind": "unknown",
                           "reason": "词典里查不到这个词", "suggest": []})

    return {"entries": entries, "duplicates": duplicates, "errors": errors,
            "online_added": online_added, "total": total}
