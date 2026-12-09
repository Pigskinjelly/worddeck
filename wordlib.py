# -*- coding: utf-8 -*-
"""学习库：与词典共用同一个 SQLite 库（words.learn = 1 即学习库成员）

设计
  · 全部词条默认都属于学习库，分类调整只改标签、不删词条，保证不遗漏。
  · 学习库不再单独维护 words.json：旧版文件在首次启动时并入数据库
    （保留例句与复习次数），然后改名为 .bak。
  · 在线更新沿用 ECDICT 切片，写入同一个库并标记 learn = 1。
"""

import csv
import hashlib
import io
import json
import os
import re
import socket
import time
import urllib.error
import urllib.request
from datetime import date, datetime
from pathlib import Path

import dictionary as dic

CONFIG_DIR = dic.CONFIG_DIR
LEGACY_WORDS = CONFIG_DIR / "words.json"
LOG_FILE = CONFIG_DIR / "update.log"

ECDICT_URL = "https://raw.githubusercontent.com/skywind3000/ECDICT/master/ecdict.csv"
ECDICT_BYTES = 62_950_000
SLICE_BYTES = 40 * 1024
MAX_NEW_PER_DAY = 24
HTTP_TIMEOUT = 8

_POOL_CACHE = {}


# ---------------------------------------------------------------- 初始化

def init_library():
    """建库、并入旧 words.json、确保所有词条都在学习库。"""
    dic.init_dictionary()
    _migrate_legacy()
    conn = dic._connect()
    conn.execute("UPDATE words SET learn = 1 WHERE learn = 0")
    conn.commit()
    conn.close()
    _POOL_CACHE.clear()


def _migrate_legacy():
    if not LEGACY_WORDS.exists():
        return
    try:
        data = json.loads(LEGACY_WORDS.read_text(encoding="utf-8"))
    except Exception:
        return
    words = data.get("words") if isinstance(data, dict) else None
    learned = (data.get("learned") or {}) if isinstance(data, dict) else {}
    rows = []
    for item in words or []:
        if not isinstance(item, dict):
            continue
        word = str(item.get("w", "")).strip()
        if not word:
            continue
        cn = str(item.get("cn", ""))
        cat1, cat2, _ = dic.classify(cn)
        rows.append({
            "w": word,
            "ipa": str(item.get("ipa", "")),
            "cn": cn,
            "pos": "",
            "src": str(item.get("src", "builtin")),
            "cat1": cat1,
            "cat2": cat2,
            "lv": int(item.get("lv", 2) or 2),
            "tag": "",
            "frq": 0,
            "note": "",
            "ex": str(item.get("ex", "")),
            "learn": 1,
            "learned_n": int(learned.get(word, 0) or 0),
        })
    if rows:
        dic.upsert_merge(rows)
        conn = dic._connect()
        try:
            conn.executemany("UPDATE words SET src = 'builtin' WHERE w = ?",
                             [(r["w"],) for r in rows])
            conn.commit()
        finally:
            conn.close()
    try:
        LEGACY_WORDS.replace(LEGACY_WORDS.with_suffix(".json.bak"))
    except Exception:
        pass


# ---------------------------------------------------------------- 统计

def total():
    conn = dic._connect()
    try:
        return conn.execute("SELECT COUNT(*) FROM words WHERE learn = 1").fetchone()[0]
    finally:
        conn.close()


def builtin_count():
    conn = dic._connect()
    try:
        return conn.execute("SELECT COUNT(*) FROM words WHERE src = 'builtin'").fetchone()[0]
    finally:
        conn.close()


def online_count():
    conn = dic._connect()
    try:
        return conn.execute(
            "SELECT COUNT(*) FROM words WHERE src IN ('online','dict','import')").fetchone()[0]
    finally:
        conn.close()


def count_of(cat1="all", cat2="all", lv=None):
    sql = "SELECT COUNT(*) FROM words WHERE learn = 1"
    args = []
    if cat1 and cat1 != "all":
        sql += " AND cat1 = ?"
        args.append(cat1)
    if cat2 and cat2 != "all":
        sql += " AND cat2 = ?"
        args.append(cat2)
    if lv:
        sql += " AND lv = ?"
        args.append(int(lv))
    conn = dic._connect()
    try:
        return conn.execute(sql, args).fetchone()[0]
    finally:
        conn.close()


# ---------------------------------------------------------------- 取词

def pick_pool(cat1="all", cat2="all", lv=None):
    """按一级/二级学科与难度取词，返回单词列表（内置精编词优先、常用词优先）。"""
    key = (cat1, cat2, lv)
    if key in _POOL_CACHE:
        return _POOL_CACHE[key]
    sql = "SELECT w FROM words WHERE learn = 1 AND (frq = 0 OR frq > 120)"
    args = []
    if cat1 and cat1 != "all":
        sql += " AND cat1 = ?"
        args.append(cat1)
    if cat2 and cat2 != "all":
        sql += " AND cat2 = ?"
        args.append(cat2)
    if lv:
        sql += " AND lv = ?"
        args.append(int(lv))
    sql += (" ORDER BY CASE WHEN src = 'builtin' THEN 0 ELSE 1 END,"
            " CASE WHEN frq > 0 THEN frq ELSE 999999 END")
    conn = dic._connect()
    try:
        pool = [r[0] for r in conn.execute(sql, args)]
    finally:
        conn.close()
    if len(_POOL_CACHE) > 3:          # 只留最近几组，避免大池长期占内存
        _POOL_CACHE.clear()
    _POOL_CACHE[key] = pool
    return pool


def get(word):
    return dic.lookup(word)


def mark_learned(word):
    conn = dic._connect()
    try:
        conn.execute("UPDATE words SET learned_n = learned_n + 1 WHERE w = ?", (word,))
        conn.commit()
    finally:
        conn.close()


def add_word(entry):
    """把一条词加入学习库（按单词去重）。返回是否新增。"""
    word = str(entry.get("w", "")).strip()
    if not word:
        return False
    if dic.lookup(word):
        conn = dic._connect()
        try:
            conn.execute("UPDATE words SET learn = 1 WHERE w = ?", (word,))
            conn.commit()
        finally:
            conn.close()
        return False
    cat1, cat2, _ = dic.classify(entry.get("cn", ""))
    row = {
        "w": word,
        "ipa": str(entry.get("ipa", "")),
        "cn": str(entry.get("cn", "")),
        "pos": "",
        "src": str(entry.get("src", "dict")),
        "cat1": entry.get("cat1") or cat1,
        "cat2": entry.get("cat2") or cat2,
        "lv": int(entry.get("lv", 2) or 2),
        "tag": "",
        "frq": 0,
        "note": "",
        "ex": str(entry.get("ex", "")),
        "learn": 1,
        "learned_n": 0,
    }
    dic.upsert_many([row])
    _POOL_CACHE.clear()
    return True


# ---------------------------------------------------------------- 在线更新

def _log(text):
    try:
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        with open(LOG_FILE, "a", encoding="utf-8") as fh:
            fh.write(f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {text}\n")
    except Exception:
        pass


def _level_from_tag(tag):
    tag = (tag or "").lower().split()
    if any(t in ("zk", "gk") for t in tag):
        return 1
    if any(t in ("cet4", "cet6", "ky") for t in tag):
        return 2
    if any(t in ("toefl", "ielts", "gre") for t in tag):
        return 3
    return 2


def _level_from_frq(rank):
    if rank <= 3000:
        return 1
    if rank <= 8000:
        return 2
    return 3


BAD_CN = ("人名", "地名", "的复数", "复数形式", "过去式", "过去分词",
          "现在分词", "比较级", "最高级", "第三人称", "缩写", "简称")


def _clean_translation(text):
    lines = [ln.strip() for ln in text.replace("\\n", "\n").split("\n") if ln.strip()]
    picked = []
    for ln in lines:
        if ln.startswith("["):
            continue
        picked.append(ln)
        if len(picked) >= 2:
            break
    if not picked:
        return ""
    cn = re.sub(r"\s+", " ", " ".join(picked)).strip()
    if not re.search(r"[\u4e00-\u9fff]", cn):
        return ""
    if len(cn) > 44:
        cn = cn[:43].rstrip("；;，, ") + "…"
    return cn


def _fetch_text(start, size=SLICE_BYTES, timeout=HTTP_TIMEOUT):
    global ECDICT_BYTES
    end = start + size - 1
    req = urllib.request.Request(
        ECDICT_URL,
        headers={"Range": f"bytes={start}-{end}",
                 "User-Agent": "WordDeck/1.4 (+local vocabulary)",
                 "Accept-Encoding": "identity"})
    buf = bytearray()
    status = 200
    deadline = time.time() + timeout + 2
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        status = getattr(resp, "status", 200)
        matched = re.match(r"bytes\s+\d+-\d+/(\d+)", resp.headers.get("Content-Range", ""))
        if matched:
            ECDICT_BYTES = int(matched.group(1))
        while len(buf) < size and time.time() < deadline:
            try:
                chunk = resp.read(8192)
            except (socket.timeout, TimeoutError):
                break
            if not chunk:
                break
            buf.extend(chunk)
    if len(buf) < 1024:
        raise TimeoutError("partial data too small")
    text = bytes(buf).decode("utf-8", errors="replace")
    if start > 0 and status == 206 and "\n" in text:
        text = text.split("\n", 1)[1]
    if "\n" in text:
        text = text.rsplit("\n", 1)[0]
    return text


def _is_timeout(exc):
    if isinstance(exc, (socket.timeout, TimeoutError)):
        return True
    return "timed out" in str(exc).lower()


def _slice_starts(day, count=5):
    span = max(1, ECDICT_BYTES - SLICE_BYTES)
    base = int(hashlib.sha1(day.isoformat().encode("utf-8")).hexdigest()[:10], 16) % span
    step = span // max(1, count)
    return [(base + i * step) % span for i in range(count)]


def _iter_candidates(text, existing):
    for row in csv.reader(io.StringIO(text)):
        if len(row) < 10:
            continue
        word, phonetic, _definition, cn_raw, _pos, _collins, _oxford, tag, _bnc, frq = row[:10]
        word = word.strip()
        if not re.fullmatch(r"[A-Za-z]{3,18}", word):
            continue
        key = word.lower()
        if key in existing:
            continue
        exchange = row[10] if len(row) > 10 else ""
        if re.search(r"(^|/)0:", exchange):
            continue
        if not frq.strip().isdigit():
            continue
        rank = int(frq)
        if rank <= 0 or rank > 15000:
            continue
        cn = _clean_translation(cn_raw)
        if not cn or any(bad in cn for bad in BAD_CN):
            continue
        cat1, cat2, note = dic.classify(cn)
        lv = _level_from_tag(tag) or _level_from_frq(rank)
        ipa = phonetic.strip()
        if ipa and not ipa.startswith("/"):
            ipa = f"/{ipa}/"
        yield {"w": key, "ipa": ipa, "cn": cn, "pos": "", "src": "online",
               "cat1": cat1, "cat2": cat2, "lv": lv, "tag": tag, "frq": rank,
               "note": note, "ex": "", "learn": 1, "learned_n": 0, "_rank": rank}


def _select(candidates, limit):
    buckets = {1: [], 2: [], 3: []}
    for item in candidates:
        buckets[item["lv"]].append(item)
    for level in buckets:
        buckets[level].sort(key=lambda x: x["_rank"])
    quota = max(1, limit // 3)
    picked = []
    for level in (1, 2, 3):
        picked.extend(buckets[level][:quota])
    if len(picked) < limit:
        rest = [w for level in (1, 2, 3) for w in buckets[level][quota:]]
        rest.sort(key=lambda x: x["_rank"])
        picked.extend(rest[: limit - len(picked)])
    picked = picked[:limit]
    for item in picked:
        item.pop("_rank", None)
    return picked


def check_update(day=None, timeout=HTTP_TIMEOUT, limit=MAX_NEW_PER_DAY):
    """检查并合并线上新增词。返回 (成功布尔, 新增数量, 说明文字)。"""
    day = day or date.today()
    conn = dic._connect()
    try:
        existing = {r[0].lower() for r in conn.execute("SELECT w FROM words")}
    finally:
        conn.close()

    candidates = []
    ok_slices = 0
    timeouts = 0
    fatal = 0
    deadline = time.time() + 18
    for start in _slice_starts(day):
        remain = deadline - time.time()
        if remain < 2:
            break
        try:
            text = _fetch_text(start, timeout=min(timeout, max(2, remain)))
        except Exception as exc:
            _log(f"fetch failed at {start}: {exc.__class__.__name__}: {exc}")
            if _is_timeout(exc) or (isinstance(exc, urllib.error.HTTPError) and exc.code == 416):
                timeouts += 1
                continue
            fatal += 1
            if fatal >= 2:
                break
            continue
        ok_slices += 1
        try:
            for entry in _iter_candidates(text, existing):
                existing.add(entry["w"])
                candidates.append(entry)
        except Exception as exc:
            _log(f"parse error: {exc!r}")

    if not candidates:
        if ok_slices == 0:
            msg = "无网络，已跳过" if fatal else "网络不稳，已跳过"
            _log(f"update skipped: ok={ok_slices} timeouts={timeouts} fatal={fatal}")
            return False, 0, msg
        return True, 0, "已是最新"

    added = _select(candidates, limit)
    if not added:
        return True, 0, "已是最新"

    dic.upsert_many(added)
    _POOL_CACHE.clear()
    _log(f"update ok: +{len(added)} words")
    return True, len(added), f"新增 {len(added)} 词"
