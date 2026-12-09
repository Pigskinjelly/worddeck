# -*- coding: utf-8 -*-
"""复习模式：从已记下的单词出题，随机顺序、无限次复习。

三种题型：
    cn2en  显示中文释义，填写英文单词
    en2cn  显示英文单词，填写中文意思
    blank  显示挖空后的单词，补全缺失字母

本模块只做纯逻辑（取词、出题、判分），不依赖 tkinter。
"""

import random
import re

KIND_CN2EN = "cn2en"
KIND_EN2CN = "en2cn"
KIND_BLANK = "blank"

KIND_NAMES = (
    (KIND_CN2EN, "中文→英文"),
    (KIND_EN2CN, "英文→中文"),
    (KIND_BLANK, "补全单词"),
)
KIND_LABEL = dict(KIND_NAMES)

SCOPE_TODAY = "today"
SCOPE_ALL = "all"
SCOPE_RANDOM = "random"
SCOPE_NAMES = (
    (SCOPE_TODAY, "仅当日"),
    (SCOPE_ALL, "全部已记下"),
    (SCOPE_RANDOM, "随机抽取"),
)

POS_RE = re.compile(r"^(?:[a-z]{1,6}\.\s*)+", re.I)
SPLIT_RE = re.compile(r"[，,；;、/|]+")
STRIP_CHARS = " \t.。:：()（）[]【】\"'“”"


class Question:
    """一道复习题。"""

    __slots__ = ("kind", "word", "prompt", "answer", "hint", "display_answer")

    def __init__(self, kind, word, prompt, answer, hint="", display_answer=""):
        self.kind = kind
        self.word = word
        self.prompt = prompt
        self.answer = answer
        self.hint = hint
        self.display_answer = display_answer or answer

    def __repr__(self):  # 便于调试
        return f"<Question {self.kind} {self.word!r}>"


# ---------------------------------------------------------------- 文本处理

def clean_cn(cn):
    """去掉词性前缀，压成一行。"""
    text = (cn or "").replace("\n", " ").strip()
    text = POS_RE.sub("", text)
    return re.sub(r"\s+", " ", text).strip()


def cn_tokens(cn):
    """把中文释义拆成可判分的义项（至少两个字的中文片段）。"""
    tokens = []
    for chunk in SPLIT_RE.split(clean_cn(cn)):
        chunk = chunk.strip(STRIP_CHARS)
        chunk = POS_RE.sub("", chunk).strip(STRIP_CHARS)
        if len(chunk) >= 2 and re.search(r"[\u4e00-\u9fff]", chunk):
            tokens.append(chunk)
    return tokens


def normalize(text):
    """英文答案归一化：忽略大小写、空格、连字符与标点。"""
    return re.sub(r"[\s\-'’.]", "", (text or "").lower())


def check_cn(cn, text):
    """中文答案判分：命中任意一个义项即算对。"""
    user = re.sub(r"[\s，,。.；;、！!？?]", "", text or "")
    if not user:
        return False
    full = re.sub(r"[\s，,。.；;、]", "", clean_cn(cn))
    if not full:
        return False
    if user == full:
        return True
    tokens = cn_tokens(cn)
    if len(user) == 1:
        return any(user == t for t in tokens)
    if user in full or full in user:
        return True
    return any(user in t or t in user for t in tokens)


def check(question, text):
    """判断答案是否正确。"""
    text = (text or "").strip()
    if not text:
        return False
    if question.kind == KIND_EN2CN:
        return check_cn(question.answer, text)
    if question.kind == KIND_BLANK:
        got = normalize(text)
        return got == normalize(question.answer) or got == normalize(question.word)
    return normalize(text) == normalize(question.word)


# ---------------------------------------------------------------- 取词

def collect_words(data, scope=SCOPE_ALL, today=None, limit=0):
    """按范围取出已记下的单词（去重、保序）。"""
    days = (data or {}).get("days") or {}
    if scope == SCOPE_TODAY:
        words = list((days.get(today) or {}).get("words") or [])
    else:
        words = []
        for key in sorted(days):
            words.extend((days[key] or {}).get("words") or [])

    seen, ordered = set(), []
    for word in words:
        key = str(word).strip().lower()
        if not key or key in seen:
            continue
        seen.add(key)
        ordered.append(str(word).strip())

    if scope == SCOPE_RANDOM and limit:
        if limit < len(ordered):
            ordered = random.sample(ordered, limit)
    return ordered


def build_entries(words, lookup):
    """把单词列表换成词条，丢掉词典里已不存在的词。"""
    entries = []
    for word in words:
        item = lookup(word)
        if item and item.get("w"):
            entries.append(item)
    return entries


# ---------------------------------------------------------------- 出题

def pick_missing(word, rng=None):
    """挑一段连续字母挖空，保留首尾字母。返回 (缺失片段, 挖空后的单词)。"""
    rng = rng or random.Random()
    letters = list(word)
    n = len(letters)
    if n <= 3:
        start, length = 1, 1
    elif n <= 6:
        start, length = 1, max(1, n // 3)
    else:
        length = max(2, int(round(n * 0.45)))
        start = rng.randint(1, max(1, n - length - 1))
    length = min(length, n - 1)
    missing = "".join(letters[start:start + length])
    masked = "".join(letters[:start] + ["_"] * length + letters[start + length:])
    return missing, masked


def make_question(entry, kind, rng=None):
    """根据词条生成一道题；题干信息不足时自动换题型。"""
    rng = rng or random.Random()
    word = entry["w"]
    cn = entry.get("cn", "")

    if kind == KIND_CN2EN and not clean_cn(cn):
        kind = KIND_BLANK
    if kind == KIND_EN2CN and not cn_tokens(cn):
        kind = KIND_CN2EN if clean_cn(cn) else KIND_BLANK

    if kind == KIND_CN2EN:
        prompt = clean_cn(cn)
        if len(prompt) > 90:
            prompt = prompt[:89].rstrip("，,；;、 ") + "…"
        return Question(kind, word, prompt, word,
                        f"{len(word)} 个字母 · 首字母 {word[0].upper()}",
                        display_answer=word)
    if kind == KIND_EN2CN:
        answer = "、".join(cn_tokens(cn)[:3]) or clean_cn(cn)
        return Question(kind, word, word, cn, "写出任意一个中文义项即可",
                        display_answer=answer)

    missing, masked = pick_missing(word, rng)
    return Question(kind, word, masked, missing,
                    f"共 {len(word)} 个字母，补全 {len(missing)} 个",
                    display_answer=f"{word}（缺 {missing}）")


def build_questions(entries, kinds=None, rng=None):
    """生成题目列表：题型轮流覆盖、题目顺序随机。"""
    rng = rng or random.Random()
    kinds = [k for k in (kinds or [k for k, _ in KIND_NAMES]) if k]
    if not kinds:
        kinds = [KIND_CN2EN, KIND_EN2CN, KIND_BLANK]

    pool = list(entries)
    rng.shuffle(pool)
    if not pool:
        return []

    # 先按题型轮转铺一遍，再打乱顺序，保证题型分布均匀且不按顺序重复
    plan = []
    while len(plan) < len(pool):
        block = kinds[:]
        rng.shuffle(block)
        plan.extend(block)
    plan = plan[:len(pool)]

    questions = [make_question(entry, kind, rng) for entry, kind in zip(pool, plan)]
    rng.shuffle(questions)
    return questions
