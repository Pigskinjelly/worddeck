# -*- coding: utf-8 -*-
"""本地词典：SQLite 存储 + 查询 / 导入 / 扩展

存储
  · %APPDATA%/WordDeck/dictionary.db：SQLite 词库，单词为主键，含音标、释义、
    词性、学科分类、难度等级、考纲标签、词频。十万级词条也能秒级前缀查询。
  · oed_seed.json：随程序分发的种子词典（约 1.2 万条），首次启动写入数据库。
  · 旧版 dictionary.json 会自动迁移进数据库并改名为 .bak。

分类与难度
  · 学科：general 通用 / computer 计算机 / accounting 会计 / business 商务 /
    medical 医学 / law 法律；无法判定时为 pending（界面显示“待确认”）
  · 难度：1 简单 / 2 困难 / 3 终极；0 表示无法判定（界面显示“待确认”）

注意：牛津词典正文受版权保护、无法随包分发；种子数据取自公开英汉词典数据集
（ECDICT，MIT 许可），字段结构与界面一致，可继续导入扩充。
"""

import csv
import io
import json
import os
import re
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

CONFIG_DIR = Path(os.environ.get("APPDATA") or Path.home()) / "WordDeck"
DB_FILE = CONFIG_DIR / "dictionary.db"
LEGACY_FILE = CONFIG_DIR / "dictionary.json"
SEED_NAME = "oed_seed.json"

# ---------------------------------------------------------------- 分类体系（两级）
# 一级门类参考教育部学科门类划分，二级子类按主流英语学习词表的专业划分方式细化
CAT1_ORDER = [
    ("general", "通用"),
    ("econ", "经济与管理"),
    ("law", "法学"),
    ("med", "医药卫生"),
    ("sci", "理学"),
    ("eng", "工程技术"),
    ("it", "计算机与信息"),
    ("hum", "人文社科"),
    ("agri", "农林"),
    ("mil", "军事"),
    ("art", "艺术体育"),
    ("name", "专名"),
    ("pending", "待确认"),
]
CAT2_ORDER = {
    "general": [("gen", "通用")],
    "econ": [("acc", "会计"), ("fin", "金融"), ("biz", "商务贸易"), ("eco", "经济")],
    "law": [("law", "法律")],
    "med": [("clin", "临床医学"), ("pharm", "药学"), ("basic", "基础医学")],
    "sci": [("math", "数学"), ("phys", "物理"), ("chem", "化学"), ("bio", "生物"),
            ("geo", "地理地质"), ("astro", "天文"), ("atmo", "气象")],
    "eng": [("mech", "机械"), ("elec", "电子电气"), ("civil", "建筑土木"), ("mine", "矿冶"),
            ("chemeng", "化工"), ("textile", "纺织"), ("nuclear", "核能")],
    "it": [("soft", "软件与算法"), ("net", "网络与通信"), ("hw", "硬件与系统")],
    "hum": [("phil", "哲学"), ("psych", "心理学"), ("edu", "教育"), ("hist", "历史"),
            ("lang", "语言"), ("religion", "宗教")],
    "agri": [("agri", "农业")],
    "mil": [("mil", "军事")],
    "art": [("art", "艺术"), ("sport", "体育"), ("film", "影视"), ("music", "音乐")],
    "name": [("person", "人名"), ("place", "地名"), ("org", "其他专名")],
    "pending": [("other", "其他标记"), ("unknown", "缺释义")],
}
LEVEL_NAME = {0: "待确认", 1: "简单", 2: "困难", 3: "终极"}
CAT1_NAME = dict(CAT1_ORDER)
CAT2_NAME = {code: name for pairs in CAT2_ORDER.values() for code, name in pairs}

# 兼容旧字段
CAT_ORDER = CAT1_ORDER
CAT_NAME = CAT1_NAME

# 释义领域标记 → (一级, 二级)
TAG_MAP = {
    # 计算机与信息
    "计": ("it", "soft"), "网络": ("it", "net"), "电脑": ("it", "hw"), "计算机": ("it", "soft"),
    # 医药卫生
    "医": ("med", "clin"), "病": ("med", "clin"), "药": ("med", "pharm"),
    "解": ("med", "basic"), "解剖": ("med", "basic"), "生理": ("med", "basic"),
    # 法学
    "法": ("law", "law"), "律": ("law", "law"), "法律": ("law", "law"),
    # 经济与管理
    "经": ("econ", "eco"), "商": ("econ", "biz"), "贸": ("econ", "biz"), "金融": ("econ", "fin"),
    "财": ("econ", "acc"), "会计": ("econ", "acc"), "审计": ("econ", "acc"), "税": ("econ", "acc"),
    # 理学
    "化": ("sci", "chem"), "有化": ("sci", "chem"), "物": ("sci", "phys"), "数": ("sci", "math"),
    "生": ("sci", "bio"), "生化": ("sci", "bio"), "植": ("sci", "bio"), "动": ("sci", "bio"),
    "鸟": ("sci", "bio"), "昆": ("sci", "bio"), "鱼": ("sci", "bio"), "微": ("sci", "bio"),
    "古生": ("sci", "bio"),
    "地": ("sci", "geo"), "地质": ("sci", "geo"), "地理": ("sci", "geo"),
    "天": ("sci", "astro"), "气": ("sci", "atmo"),
    # 工程技术
    "机": ("eng", "mech"), "电": ("eng", "elec"), "建": ("eng", "civil"),
    "矿": ("eng", "mine"), "冶": ("eng", "mine"), "化工": ("eng", "chemeng"),
    "纺": ("eng", "textile"), "核": ("eng", "nuclear"),
    # 农林 / 军事 / 艺术体育
    "农": ("agri", "agri"), "军": ("mil", "mil"),
    "体": ("art", "sport"), "艺": ("art", "art"), "电影": ("art", "film"), "音": ("art", "music"),
    # 人文社科
    "哲": ("hum", "phil"), "心": ("hum", "psych"), "教": ("hum", "edu"), "史": ("hum", "hist"),
    "语": ("hum", "lang"), "宗": ("hum", "religion"), "希神": ("hum", "religion"),
    "美": ("hum", "lang"), "英": ("hum", "lang"), "拉": ("hum", "lang"),
    "古语": ("hum", "lang"), "复": ("hum", "lang"),
    "主英国英语": ("hum", "lang"), "美国英语": ("hum", "lang"), "英国英语": ("hum", "lang"),
    # 专名（不再混在待确认里）
    "人名": ("name", "person"), "地名": ("name", "place"),
    "美国": ("name", "place"), "英格兰人姓氏": ("name", "person"),
    "爱尔兰姓氏": ("name", "person"), "苏格兰人姓氏": ("name", "person"),
    "德国": ("name", "place"), "英国": ("name", "place"), "法国": ("name", "place"),
    "日本": ("name", "place"), "意大利": ("name", "place"), "俄罗斯": ("name", "place"),
    "西班牙": ("name", "place"), "加拿大": ("name", "place"), "澳大利亚": ("name", "place"),
    "巴西": ("name", "place"), "苏": ("name", "place"),
    "姓氏": ("name", "person"), "女子名": ("name", "person"), "男子名": ("name", "person"),
    # 其余常见标记
    "生物": ("sci", "bio"), "心理": ("hum", "psych"), "摄": ("art", "film"), "印": ("art", "art"),
    "俚": ("hum", "lang"), "俚语": ("hum", "lang"), "口语": ("hum", "lang"),
    "古": ("hum", "lang"), "前缀": ("hum", "lang"), "后缀": ("hum", "lang"),
    "总称": ("hum", "lang"), "单复同": ("hum", "lang"),
    "美俚": ("hum", "lang"), "美国俚语": ("hum", "lang"), "废语": ("hum", "lang"),
    "口": ("hum", "lang"), "苏格兰英语": ("hum", "lang"),
    "生态": ("sci", "bio"), "酯": ("sci", "chem"),
    "德": ("name", "place"), "意": ("name", "place"),
    "空": ("eng", "mech"), "电子": ("eng", "elec"),
}

# 经济与管理下的二级细分关键词（用于纠正 [经] 被笼统归到经济的情况）
ACC_WORDS = ("会计", "帐", "账", "分录", "折旧", "摊销", "应收", "应付", "借方", "贷方",
             "审计", "报表", "资产负债", "损益", "凭证", "对账", "记账", "结账", "成本核算",
             "预算", "决算", "发票", "纳税", "报税", "资产", "负债", "权益", "科目", "计提",
             "结转", "余额", "试算", "簿记", "出纳", "税金", "税率", "帐目", "账目")
FIN_WORDS = ("利率", "股票", "债券", "汇率", "贷款", "基金", "证券", "期货", "投资", "信贷",
             "存款", "银行", "保险", "股息", "红利", "市值", "融资")
IT_WORDS = ("数据库", "程序", "计算机", "软件", "硬件", "网络", "算法", "数据", "代码",
            "服务器", "内存", "处理器", "编译", "编程", "接口", "协议", "缓存", "字节", "磁盘")
MED_WORDS = ("疾病", "症状", "治疗", "手术", "药物", "临床", "感染", "炎症", "肿瘤", "免疫",
             "病人", "诊断", "病理", "病毒", "细菌", "症")
BIZ_WORDS = ("贸易", "营销", "销售", "批发", "零售", "采购", "供应链", "物流", "品牌",
             "客户", "谈判", "订单", "合同", "广告", "促销", "渠道", "经销商", "售后")

TAG_RE = re.compile(r"\[([^\[\]]{1,8})\]")
WORD_RE = re.compile(r"[A-Za-z][A-Za-z'\- ]{0,28}")

_TOTAL = -1


# ---------------------------------------------------------------- 连接

def _connect():
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_FILE, timeout=10)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=NORMAL")
    return conn


def _ensure_schema(conn):
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS words (
            w     TEXT PRIMARY KEY COLLATE NOCASE,
            ipa   TEXT DEFAULT '',
            cn    TEXT DEFAULT '',
            pos   TEXT DEFAULT '',
            src   TEXT DEFAULT '',
            cat1  TEXT DEFAULT 'general',
            cat2  TEXT DEFAULT 'gen',
            lv    INTEGER DEFAULT 0,
            tag   TEXT DEFAULT '',
            frq   INTEGER DEFAULT 0,
            note  TEXT DEFAULT '',
            ex    TEXT DEFAULT '',
            learn INTEGER DEFAULT 0,
            learned_n INTEGER DEFAULT 0
        );
    """)
    cols = {r[1] for r in conn.execute("PRAGMA table_info(words)")}
    for name, ddl in (("cat1", "TEXT DEFAULT 'general'"), ("cat2", "TEXT DEFAULT 'gen'"),
                      ("ex", "TEXT DEFAULT ''"), ("learn", "INTEGER DEFAULT 0"),
                      ("learned_n", "INTEGER DEFAULT 0")):
        if name not in cols:
            conn.execute(f"ALTER TABLE words ADD COLUMN {name} {ddl}")
    conn.executescript("""
        CREATE INDEX IF NOT EXISTS idx_words_cat1  ON words(cat1);
        CREATE INDEX IF NOT EXISTS idx_words_cat2  ON words(cat2);
        CREATE INDEX IF NOT EXISTS idx_words_lv    ON words(lv);
        CREATE INDEX IF NOT EXISTS idx_words_frq   ON words(frq);
        CREATE INDEX IF NOT EXISTS idx_words_learn ON words(learn);
    """)
    conn.commit()


# ---------------------------------------------------------------- 分类 / 难度

def classify(cn, pos=""):
    """按释义里的领域标记判定学科，返回 (一级, 二级, 备注)。"""
    text = cn or ""
    # 首个义项里出现会计/金融/商务关键词时优先按关键词归类，
    # 避免 "accounting 会计学…[计]帐户处理" 被后置的专业标记带到计算机类
    econ = _econ_keyword(text)
    if econ:
        return "econ", econ, "按释义关键词归类"
    head = text.split("；")[0].split(";")[0][:28]
    if any(k in head for k in IT_WORDS):
        return "it", "soft", "按释义关键词归类"
    if any(k in head for k in MED_WORDS):
        return "med", "clin", "按释义关键词归类"
    tags = TAG_RE.findall(text)
    for tag in tags:
        mapped = TAG_MAP.get(tag)
        if not mapped:
            continue
        cat1, cat2 = mapped
        if cat1 == "econ":
            cat2 = _refine_econ(text, cat2)
        return cat1, cat2, ""
    if tags:
        return "pending", "other", "未收录标记 [" + "/".join(tags[:2]) + "]"
    if not text.strip():
        return "pending", "unknown", "缺少中文释义"
    return "general", "gen", ""


def _econ_keyword(text):
    """只看释义首个义项，避免多义词被次要义项带偏。"""
    head = (text or "").split("；")[0].split(";")[0][:28]
    if any(k in head for k in ACC_WORDS):
        return "acc"
    if any(k in head for k in FIN_WORDS):
        return "fin"
    if any(k in head for k in BIZ_WORDS):
        return "biz"
    return ""


def _refine_econ(text, default):
    """[经] 这类笼统标记再按关键词细分到会计 / 金融 / 商务。"""
    if any(k in text for k in ACC_WORDS):
        return "acc"
    if any(k in text for k in FIN_WORDS):
        return "fin"
    if any(k in text for k in BIZ_WORDS):
        return "biz"
    return default


def level_from(tag, frq):
    """考纲标签优先，其次词频；都没有则待确认（0）。"""
    tag = (tag or "").lower().split()
    if any(t in ("zk", "gk") for t in tag):
        return 1
    if any(t in ("cet4", "cet6", "ky") for t in tag):
        return 2
    if any(t in ("toefl", "ielts", "gre") for t in tag):
        return 3
    if frq and frq > 0:
        if frq <= 3000:
            return 1
        if frq <= 8000:
            return 2
        return 3
    return 0


def assign(cn, tag, frq):
    """学科 + 难度 + 备注：无词频时按生僻词归入终极，只有连释义都缺才留待确认。"""
    cat1, cat2, note = classify(cn)
    lv = level_from(tag, frq)
    if lv == 0:
        if (cn or "").strip():
            lv = 3
            note = (note + "；" if note else "") + "无词频与考纲信息，按生僻词归入终极"
        else:
            note = (note + "；" if note else "") + "缺少词频、考纲与释义，难度待确认"
    return cat1, cat2, lv, note


def _norm(entry):
    if not isinstance(entry, dict):
        return None
    word = str(entry.get("w", "")).strip()
    if not re.fullmatch(r"[A-Za-z][A-Za-z'\-]{0,27}", word):
        return None
    cn = str(entry.get("cn", "")).strip()
    if entry.get("cat1") and entry.get("cat2"):
        cat1, cat2 = entry["cat1"], entry["cat2"]
        note = str(entry.get("note", "")).strip()
        lv = int(entry.get("lv", 0) or 0)
    else:
        cat1, cat2, note = classify(cn)
        lv = int(entry.get("lv", -1))
        if lv < 0:
            lv = level_from(entry.get("tag", ""), int(entry.get("frq", 0) or 0))
            if lv == 0 and cn:
                lv = 3
                note = (note + "；" if note else "") + "无词频与考纲信息，按生僻词归入终极"
    return {
        "w": word,
        "ipa": str(entry.get("ipa", "")).strip(),
        "cn": cn,
        "pos": str(entry.get("pos", "")).strip(),
        "src": str(entry.get("src", "seed")),
        "cat1": cat1,
        "cat2": cat2,
        "lv": max(0, min(3, lv)),
        "tag": str(entry.get("tag", "")).strip(),
        "frq": int(entry.get("frq", 0) or 0),
        "note": note,
        "ex": str(entry.get("ex", "")).strip(),
        "learn": int(entry.get("learn", 1) or 0),
        "learned_n": int(entry.get("learned_n", 0) or 0),
    }


# ---------------------------------------------------------------- 初始化

def resource_path(name):
    base = getattr(sys, "_MEIPASS", None)
    if base:
        return Path(base) / name
    return Path(__file__).resolve().parent / name


def _read_seed():
    path = resource_path(SEED_NAME)
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return []
    items = data.get("entries") if isinstance(data, dict) else data
    out = []
    for raw in items or []:
        item = _norm(raw)
        if item:
            out.append(item)
    return out


def upsert_many(rows, conn=None, commit=True):
    """批量写入（已存在的单词不覆盖，保留先入库的版本）。"""
    own = conn is None
    conn = conn or _connect()
    payload = [(r["w"], r["ipa"], r["cn"], r["pos"], r["src"], r["cat1"], r["cat2"],
                r["lv"], r["tag"], r["frq"], r["note"], r["ex"], r["learn"], r["learned_n"])
               for r in rows]
    conn.executemany(
        "INSERT OR IGNORE INTO words (w, ipa, cn, pos, src, cat1, cat2, lv, tag, frq, note, ex, learn, learned_n) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)", payload)
    if commit:
        conn.commit()
    if own:
        conn.close()
    return len(payload)


def upsert_merge(rows, conn=None):
    """插入或更新：保留已有分类，补齐例句、学习标记与复习次数。"""
    own = conn is None
    conn = conn or _connect()
    payload = [(r["w"], r["ipa"], r["cn"], r["pos"], r["src"], r["cat1"], r["cat2"],
                r["lv"], r["tag"], r["frq"], r["note"], r["ex"], r["learn"], r["learned_n"])
               for r in rows]
    conn.executemany("""
        INSERT INTO words (w, ipa, cn, pos, src, cat1, cat2, lv, tag, frq, note, ex, learn, learned_n)
        VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)
        ON CONFLICT(w) DO UPDATE SET
            ex = CASE WHEN excluded.ex <> '' THEN excluded.ex ELSE words.ex END,
            learn = 1,
            learned_n = MAX(IFNULL(words.learned_n, 0), excluded.learned_n),
            cat1 = CASE WHEN excluded.src = 'builtin' THEN excluded.cat1 ELSE words.cat1 END,
            cat2 = CASE WHEN excluded.src = 'builtin' THEN excluded.cat2 ELSE words.cat2 END,
            src = CASE WHEN excluded.src = 'builtin' THEN 'builtin' ELSE words.src END
    """, payload)
    if commit if False else True:
        conn.commit()
    if own:
        conn.close()
    return len(payload)


def _ensure_db_file():
    """首次运行时，从随包分发的压缩词库还原数据库（比逐条导入快得多）。"""
    if DB_FILE.exists():
        return
    bundled = resource_path("dictionary.db.gz")
    if not bundled.exists():
        return
    try:
        import gzip
        import shutil
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        tmp = DB_FILE.with_name(DB_FILE.name + ".tmp")
        with gzip.open(bundled, "rb") as src, open(tmp, "wb") as dst:
            shutil.copyfileobj(src, dst, 1 << 20)
        tmp.replace(DB_FILE)
    except Exception:
        pass


def init_dictionary():
    """建表、写入种子、迁移旧 JSON，返回词条总数。"""
    global _TOTAL
    _ensure_db_file()
    conn = _connect()
    _ensure_schema(conn)
    count = conn.execute("SELECT COUNT(*) FROM words").fetchone()[0]
    if count == 0:
        seed = _read_seed()
        if seed:
            upsert_many(seed, conn=conn, commit=False)
            conn.commit()
    # 旧版 dictionary.json 迁移
    if LEGACY_FILE.exists():
        try:
            data = json.loads(LEGACY_FILE.read_text(encoding="utf-8"))
            items = data.get("entries") if isinstance(data, dict) else data
            rows = [x for x in (_norm(i) for i in items or []) if x]
            if rows:
                upsert_many(rows, conn=conn, commit=False)
                conn.commit()
            LEGACY_FILE.replace(LEGACY_FILE.with_suffix(".json.bak"))
        except Exception:
            pass
    _TOTAL = conn.execute("SELECT COUNT(*) FROM words").fetchone()[0]
    conn.close()
    return _TOTAL


def total():
    global _TOTAL
    if _TOTAL >= 0:
        return _TOTAL
    if not DB_FILE.exists():
        return 0
    conn = _connect()
    _TOTAL = conn.execute("SELECT COUNT(*) FROM words").fetchone()[0]
    conn.close()
    return _TOTAL


# ---------------------------------------------------------------- 查询

_COLS = "w, ipa, cn, pos, cat1, cat2, lv, tag, frq, src, note, ex"


def _rows(cur):
    keys = ("w", "ipa", "cn", "pos", "cat1", "cat2", "lv", "tag", "frq", "src", "note", "ex")
    return [dict(zip(keys, r)) for r in cur.fetchall()]


def _filters(cat1, cat2, lv):
    sql, args = "", []
    if cat1 and cat1 != "all":
        sql += " AND cat1 = ?"
        args.append(cat1)
    if cat2 and cat2 != "all":
        sql += " AND cat2 = ?"
        args.append(cat2)
    if lv and lv != "all":
        sql += " AND lv = ?"
        args.append(int(lv))
    return sql, args


CJK_RE = re.compile(r"[\u4e00-\u9fff]")
CN_SPLIT_RE = re.compile(r"[，,；;、/|\s]+")
CN_POS_RE = re.compile(r"(^|[\s,，;；、/|])(?:[a-z]{1,6}\.(?:\s*&\s*)?\s*)+", re.I)
CN_TAG_RE = re.compile(r"\[[^\]]{1,12}\]")
CN_INFLECT_RE = re.compile(r"[（(][^）)]*(?:复数|过去式|过去分词|现在分词|比较级|最高级|第三人称)")


def has_chinese(text):
    """是否包含中文（用于决定走英文前缀检索还是中文释义检索）。"""
    return bool(CJK_RE.search(text or ""))


def _cn_terms(keyword):
    text = re.sub(r"[\s\u3000]+", " ", (keyword or "").strip())
    parts = [p.strip() for p in re.split(r"[\s,，;；、。]+", text) if p.strip()]
    return parts


def _cn_senses(cn):
    """把中文释义拆成义项，去掉词性（含中途切换的 v./n.）与 [经] 这类标记。"""
    text = CN_TAG_RE.sub(" ", cn or "")
    # 词性标记既可能出现在开头，也可能夹在多个义项之间（"n. 书, 籍 v. 登记, 预订"）
    text = CN_POS_RE.sub(r"\1 ", text)
    out = []
    for seg in CN_SPLIT_RE.split(text):
        seg = seg.strip("（）()[]【】 ")
        if seg:
            out.append(seg)
    return out


def _cn_relevance(cn, terms):
    """中文检索相关度：义项完全相等最优先，越靠前、越短越相关。"""
    senses = _cn_senses(cn)
    if not senses:
        return 0.0
    total = 0.0
    for term in terms:
        best = 0.0
        for i, seg in enumerate(senses):
            if seg == term:
                score = 120 - i * 4
            elif seg.startswith(term):
                # "(计算机)BASIC语言" 这类括号里的领域标签不是词义，直接跳过
                if len(seg) > len(term) and seg[len(term)] in ")）]】":
                    continue
                score = 100 - i * 4 - min(8, max(0, len(seg) - len(term)) // 2)
            elif term in seg:
                ratio = len(term) / max(1, len(seg))     # 关键词占义项比例越高越相关
                score = 80 - i * 4 + 20 * ratio
            else:
                continue
            if score > best:
                best = score
        total += max(0.0, best)
    return total / max(1, len(terms))


def _cn_freq_bonus(frq):
    if not frq or frq <= 0:
        return 0
    if frq <= 2000:
        return 45
    if frq <= 5000:
        return 36
    if frq <= 15000:
        return 24
    if frq <= 50000:
        return 12
    return 4


def search(keyword, cat1=None, cat2=None, lv=None, limit=60):
    """英文按前缀 / 包含检索；中文按释义反查（义项匹配 + 词频综合排序）。"""
    conn = _connect()
    try:
        where, args = _filters(cat1, cat2, lv)
        kw = (keyword or "").strip()
        order = "ORDER BY CASE WHEN frq > 0 THEN frq ELSE 999999 END, length(w)"
        if not kw:
            cur = conn.execute(f"SELECT {_COLS} FROM words WHERE 1=1{where} {order} LIMIT ?",
                               (*args, limit))
            return _rows(cur)

        if has_chinese(kw):
            terms = _cn_terms(kw)
            if not terms:
                return []
            cond = "".join(" AND cn LIKE ?" for _ in terms)
            cond_args = [f"%{t}%" for t in terms]
            # 先按常用度取一批候选，再在 Python 里按“义项位置”精确排序
            cap = max(limit * 8, 400)
            cur = conn.execute(
                f"SELECT {_COLS} FROM words WHERE 1=1{cond}{where} "
                "ORDER BY CASE WHEN frq > 0 THEN 0 ELSE 1 END, frq, length(cn) LIMIT ?",
                (*cond_args, *args, cap))
            rows = _rows(cur)
            scored = []
            for row in rows:
                rel = _cn_relevance(row.get("cn", ""), terms)
                if rel <= 0:
                    continue
                frq = int(row.get("frq", 0) or 0)
                score = rel + _cn_freq_bonus(frq)
                if CN_INFLECT_RE.search(row.get("cn", "") or ""):
                    score -= 18       # 复数 / 过去式等变形词条排在原形之后
                scored.append((score, frq if frq > 0 else 10 ** 9,
                               len(row.get("cn", "") or ""), row))
            scored.sort(key=lambda x: (-x[0], x[1], x[2], len(x[3].get("w", ""))))
            return [item[3] for item in scored[:limit]]

        cur = conn.execute(
            f"SELECT {_COLS} FROM words WHERE w LIKE ?{where} {order} LIMIT ?",
            (kw + "%", *args, limit))
        rows = _rows(cur)
        if len(rows) < limit:
            seen = {r["w"].lower() for r in rows}
            cur = conn.execute(
                f"SELECT {_COLS} FROM words WHERE w LIKE ? AND w NOT LIKE ?{where} {order} LIMIT ?",
                (f"%{kw}%", kw + "%", *args, limit - len(rows)))
            rows += [r for r in _rows(cur) if r["w"].lower() not in seen]
        return rows
    finally:
        conn.close()


def lookup(word):
    conn = _connect()
    try:
        cur = conn.execute(f"SELECT {_COLS} FROM words WHERE w = ?", ((word or "").strip(),))
        rows = _rows(cur)
        return rows[0] if rows else None
    finally:
        conn.close()


def level_of(entry):
    lv = int(entry.get("lv", 0) or 0)
    if lv:
        return lv
    return level_from(entry.get("tag", ""), int(entry.get("frq", 0) or 0))


def stats():
    """按一级/二级学科、难度统计，用于界面显示与报告。"""
    conn = _connect()
    try:
        by_cat1 = dict(conn.execute("SELECT cat1, COUNT(*) FROM words GROUP BY cat1").fetchall())
        by_cat2 = dict(conn.execute("SELECT cat2, COUNT(*) FROM words GROUP BY cat2").fetchall())
        by_lv = dict(conn.execute("SELECT lv, COUNT(*) FROM words GROUP BY lv").fetchall())
        learn = conn.execute("SELECT COUNT(*) FROM words WHERE learn=1").fetchone()[0]
        return {"total": total(), "by_cat1": by_cat1, "by_cat2": by_cat2,
                "by_lv": by_lv, "learn": learn}
    finally:
        conn.close()


# ---------------------------------------------------------------- 加入学习词库

def add_to_learning(word):
    import wordlib as wl
    entry = lookup(word)
    if not entry:
        return False, "词典里没有这个词"
    if not entry.get("cn"):
        return False, "该词条缺少释义"
    added = wl.add_word({
        "w": entry["w"],
        "ipa": entry.get("ipa", ""),
        "cn": entry["cn"],
        "ex": entry.get("ex", ""),
        "lv": level_of(entry) or 2,
        "cat1": entry.get("cat1", "general"),
        "cat2": entry.get("cat2", "gen"),
        "src": "dict",
    })
    return (True, f"已加入学习词库：{entry['w']}") if added else (False, "学习词库中已有该词")


# ---------------------------------------------------------------- 导入

def _parse_csv(text):
    rows = list(csv.reader(io.StringIO(text)))
    if not rows:
        return []
    head = [c.strip().lower() for c in rows[0]]
    has_header = any(c in ("word", "单词", "w") for c in head)
    out = []
    for row in rows[1:] if has_header else rows:
        if not row:
            continue
        word = row[0].strip()
        ipa = row[1].strip() if len(row) > 1 else ""
        cn = row[2].strip() if len(row) > 2 else (row[1].strip() if len(row) > 1 else "")
        out.append({"w": word, "ipa": ipa, "cn": cn, "src": "import"})
    return out


def _parse_txt(text):
    out = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        parts = re.split(r"[\t,，|]+|\s{2,}", line, maxsplit=1)
        word = parts[0].strip()
        cn = parts[1].strip() if len(parts) > 1 else ""
        if word:
            out.append({"w": word, "ipa": "", "cn": cn, "src": "import"})
    return out


def import_file(path):
    """导入 json / csv / txt 词表，返回 (新增数, 跳过数, 提示)。"""
    global _TOTAL
    path = Path(path)
    try:
        if path.suffix.lower() == ".json":
            raw = json.loads(path.read_text(encoding="utf-8"))
            items = raw.get("entries") or raw.get("words") if isinstance(raw, dict) else raw
            items = items or []
        else:
            text = path.read_text(encoding="utf-8", errors="replace")
            items = _parse_csv(text) if path.suffix.lower() == ".csv" else _parse_txt(text)
    except Exception as exc:
        return 0, 0, f"读取失败：{exc.__class__.__name__}"

    cleaned = [x for x in (_norm(dict(i, src="import")) for i in items or []) if x]
    if not cleaned:
        return 0, len(items or []), "没有解析到可用词条"

    conn = _connect()
    before = conn.execute("SELECT COUNT(*) FROM words").fetchone()[0]
    upsert_many(cleaned, conn=conn, commit=True)
    after = conn.execute("SELECT COUNT(*) FROM words").fetchone()[0]
    conn.close()
    _TOTAL = after
    added = after - before
    return added, len(cleaned) - added, f"导入完成，新增 {added} 条"
