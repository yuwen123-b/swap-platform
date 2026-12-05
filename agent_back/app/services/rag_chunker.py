"""RAG 知识块预处理：切块、content_hash、关键词。

设计边界（与第 1、2 步解耦）：
- 纯函数模块：不连数据库、不调 embedding、不读 RAG_ENABLED 等任何配置；
- 只做三件事：chunk_content（切块）、content_hash（指纹）、tokenize/make_keywords（关键词）；
- tokenize() 是索引侧与查询侧共用的唯一分词入口，后续检索器必须复用本函数，
  不得另写一套，保证「索引与查询同一分词逻辑」；
- 本模块只产出内存结构，写库由后续 build_rag_index.py 负责（本轮不写）。

CHUNK_SIZE / CHUNK_OVERLAP 与第 1 步 config.py 的 rag_chunk_size=250 /
rag_chunk_overlap=50 默认值一致，但这里刻意写死为模块常量：本轮不读配置。
"""
from __future__ import annotations

import hashlib
import re
from typing import Any, Iterable

# 与 config.py 默认值一致，但不从 settings 读取
CHUNK_SIZE = 250
CHUNK_OVERLAP = 50

# ---------------------------------------------------------------------------
# 内置停用词表（不引外部停用词库）
# 只收通用功能词；业务词（物品/积分/商家/回收等）刻意保留以免损失区分度。
# ---------------------------------------------------------------------------
STOPWORDS_ZH = frozenset({
    "的", "了", "和", "是", "在", "有", "就", "不", "也", "都", "要", "会",
    "能", "可", "以", "对", "把", "被", "从", "到", "与", "及", "或", "这",
    "那", "之", "其", "而", "且", "若", "则", "者", "所", "如", "于", "为",
    "一个", "一种", "一些", "可以", "需要", "什么", "怎么", "如何", "这个",
    "那个", "以及", "并且", "但是", "因为", "所以", "如果", "然后", "时候",
    "一下", "一种", "已经", "还是", "之后", "之前", "之间", "通过", "进行",
})
STOPWORDS_EN = frozenset({
    "the", "a", "an", "and", "or", "but", "is", "are", "was", "were",
    "of", "to", "in", "on", "for", "with", "as", "at", "by", "it",
    "this", "that", "be", "from", "not", "no", "if", "then", "than",
})

# 句末标点（优先级最高）、分句标点（次优先）
_SENT_END = re.compile(r"(?<=[。？！；])")
_CLAUSE_END = re.compile(r"(?<=[，、,;：])")
# 纯中文串 / 纯英文串 / 纯数字串
_TOKEN_RE = re.compile(r"[\u4e00-\u9fff]+|[A-Za-z]+|\d+")

# jieba 可选：不可用自动降级 char_ngram，保证纯 Python 可跑
try:  # pragma: no cover - 取决于运行环境是否安装 jieba
    import jieba as _jieba  # type: ignore
except ImportError:  # pragma: no cover
    _jieba = None


def jieba_available() -> bool:
    """返回当前是否走 jieba 分支，供 dry-run 报告与自检使用。"""
    return _jieba is not None


def _normalize(token: str) -> str | None:
    """停用词/词性过滤：只保留纯中文(>=2字)、纯英文词、纯数字串。"""
    t = token.strip().lower()
    if not t or t in STOPWORDS_ZH or t in STOPWORDS_EN:
        return None
    if re.fullmatch(r"[\u4e00-\u9fff]+", t):
        return t if len(t) >= 2 else None
    if re.fullmatch(r"[a-z]+|\d+", t):
        return t
    return None


def _char_ngram(text: str) -> list[str]:
    """char_ngram 降级：中文按 2-gram，英文/数字按整词，去停用词。"""
    out: list[str] = []
    for seg in _TOKEN_RE.findall(text):
        if re.fullmatch(r"[\u4e00-\u9fff]+", seg):
            if seg in STOPWORDS_ZH:
                continue
            if len(seg) == 1:
                # 单字中文无法构成 2-gram，丢弃（避免噪声）
                continue
            out.extend(seg[i:i + 2] for i in range(len(seg) - 1))
        else:
            token = _normalize(seg)
            if token:
                out.append(token)
    return out


def tokenize(text: str) -> list[str]:
    """索引与查询共用的唯一分词入口。

    jieba 可用 → jieba.lcut + 停用词过滤；
    jieba 不可用 → _char_ngram（中文 2-gram / 英文数字整词）。
    """
    if _jieba is not None:
        raw = _jieba.lcut(text)
        out: list[str] = []
        for seg in raw:
            if re.fullmatch(r"[\u4e00-\u9fff]+|[A-Za-z]+|\d+", seg.strip()):
                token = _normalize(seg)
                if token and token not in out:
                    out.append(token)
        return out
    # 降级分支：保序去重
    out = []
    for token in _char_ngram(text):
        if token not in out:
            out.append(token)
    return out


def make_keywords(text: str) -> str:
    """把 tokenize 结果拼成空格分隔字符串，供 JSON keywords 字段使用。"""
    return " ".join(tokenize(text))


def _split_sentences(text: str) -> list[str]:
    """把长文本切成句子单元：优先句末标点 → 分句标点 → 硬切。

    返回的每个单元都是完整可读的子串，作为切块的最小粒度，
    保证块边界永远落在句子边界上，不出现半句话开头。
    """
    units: list[str] = []
    for part in _SENT_END.split(text):
        if not part:
            continue
        if len(part) <= CHUNK_SIZE:
            units.append(part)
            continue
        # 无句末标点的超长段：退到分句标点
        for clause in _CLAUSE_END.split(part):
            if not clause:
                continue
            if len(clause) <= CHUNK_SIZE:
                units.append(clause)
            else:
                # 最后手段：硬切（此时已无标点可用）
                for i in range(0, len(clause), CHUNK_SIZE):
                    units.append(clause[i:i + CHUNK_SIZE])
    return units


def chunk_content(content: str) -> list[str]:
    """按 250 字切、50 字重叠，句子对齐滑动窗口。

    - content <= 250 字：整条一块（chunk_no=0）；
    - content > 250 字：按句子单元累加到接近 250 字成块，
      下一块从上块末尾回退约 50 字的句子边界开始（重叠区整句对齐）。
    """
    if len(content) <= CHUNK_SIZE:
        return [content]

    sentences = _split_sentences(content)
    if not sentences:
        return [content]
    if len(sentences) == 1:
        # 极端情况：整段无任何标点，只能硬切（带 50 字重叠）
        step = CHUNK_SIZE - CHUNK_OVERLAP
        return [content[i:i + CHUNK_SIZE] for i in range(0, len(content), step)]

    chunks: list[str] = []
    i = 0
    n = len(sentences)
    while i < n:
        j = i
        total = 0
        while j < n and total + len(sentences[j]) <= CHUNK_SIZE:
            total += len(sentences[j])
            j += 1
        if j == i:  # 单个句子就超过 250 字，只能单独成块
            j = i + 1
        chunks.append("".join(sentences[i:j]))
        if j >= n:
            break

        # 回退约 CHUNK_OVERLAP 字，停在句子边界，保证下一块不半句开头
        back = 0
        k = j - 1
        while k > i and back < CHUNK_OVERLAP:
            back += len(sentences[k])
            k -= 1
        next_i = max(k + 1, i + 1)
        if next_i >= n:
            break
        i = next_i
    return chunks


def content_hash(category: str, title: str, content: str) -> str:
    """按第 2 步表注释约定：sha256(category + title + content)。

    注意不含 knowledge_key；多块条目每块用自己的 content 计算。
    """
    raw = f"{category}{title}{content}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def build_chunks(entry: dict[str, Any]) -> list[dict[str, Any]]:
    """把一条 JSON 知识源展开为若干块字典（仅供内存/dry-run 使用）。"""
    parts = chunk_content(entry["content"])
    out: list[dict[str, Any]] = []
    for chunk_no, part in enumerate(parts):
        out.append({
            "knowledge_key": entry["knowledge_key"],
            "category": entry["category"],
            "title": entry["title"],
            "chunk_no": chunk_no,
            "content": part,
            "char_count": len(part),
            "content_hash": content_hash(entry["category"], entry["title"], part),
            "keywords": make_keywords(part),
        })
    return out


def build_all(entries: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """批量展开，保持 JSON 原始顺序。"""
    out: list[dict[str, Any]] = []
    for entry in entries:
        out.extend(build_chunks(entry))
    return out
