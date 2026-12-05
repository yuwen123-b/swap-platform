"""RAG 检索器：只做检索，不做业务。

对外接口：
    retrieve(question, top_k=None) -> dict
    {
      "status": "disabled"|"hit"|"miss"|"timeout"|"error",
      "hits": [{"chunk_id","score","normalized_score","title","category","content"}, ...],
      "duration_ms": int,
      "detail": str
    }

内部结构：
    KeywordRetriever   —— 默认，读库 + BM25（纯 Python）+ 归一化 + Top-K
    EmbeddingRetriever —— 仅占位，retrieve() 抛 NotImplementedError
    _dispatch(name)    —— 按 settings.rag_retriever 分发

设计边界：
- 分词复用 rag_chunker.tokenize（索引/查询同源），不另写一套；
- BM25 纯 Python 实现，不引入 rank_bm25 / sentence-transformers / torch；
- 不读 rag_embedding_* 配置、不调 embedding 接口；
- 不接 agent.py、不改 prompt、不写库。
"""
from __future__ import annotations

import logging
import math
import time
from collections import Counter, defaultdict
from typing import Any

from app.core.config import settings
from app.db.pool import connection
from app.services.rag_chunker import tokenize

logger = logging.getLogger(__name__)

# BM25 参数（模块常量，不读配置）
K1 = 1.5
B = 0.75

# 可注入时钟：测试可 monkeypatch 本符号验证超时分支
CLOCK = time.monotonic

# 固定读库 SQL：不 SELECT *，带 LIMIT，防止全表加载
_SQL = (
    "SELECT id, title, content, category, keywords "
    "FROM rag_knowledge_chunk "
    "WHERE enabled = 1 "
    "ORDER BY id "
    "LIMIT %s"
)


def _result(status: str, hits: list | None = None, detail: str = "", start: float | None = None) -> dict:
    """统一返回结构；所有状态都填 duration_ms。"""
    if start is None:
        start = CLOCK()
    duration_ms = int(max(0.0, (CLOCK() - start) * 1000))
    return {
        "status": status,
        "hits": hits or [],
        "duration_ms": duration_ms,
        "detail": detail,
    }


def _doc_tokens(row: dict[str, Any]) -> list[str]:
    """文档 token：优先读 keywords（空格分隔，由 chunker 生成），为空回退 tokenize(content)。"""
    keywords = (row.get("keywords") or "").strip()
    if keywords:
        return keywords.split()
    return tokenize(row.get("content") or "")


def _bm25_scores(query_tokens: list[str], doc_tokens_list: list[list[str]]) -> list[float]:
    """标准 BM25 纯 Python 实现，返回每个文档的 raw 分。

    IDF = ln(1 + (N - df + 0.5) / (df + 0.5))
    score = Σ IDF(q) * tf(q,D) * (k1+1) / (tf + k1 * (1 - b + b*|D|/avgdl))
    """
    n = len(doc_tokens_list)
    if n == 0:
        return []
    avgdl = sum(len(d) for d in doc_tokens_list) / n
    if avgdl <= 0:
        avgdl = 1.0  # 防除零（全空文档）

    df: dict[str, int] = defaultdict(int)
    for doc in doc_tokens_list:
        for term in set(doc):
            df[term] += 1

    # 查询词保序去重，避免重复词重复计分
    unique_q = list(dict.fromkeys(query_tokens))
    scores: list[float] = []
    for doc in doc_tokens_list:
        dl = len(doc)
        tf = Counter(doc)
        total = 0.0
        for term in unique_q:
            freq = tf.get(term, 0)
            if freq == 0:
                continue
            term_df = df.get(term, 0)
            idf = math.log(1.0 + (n - term_df + 0.5) / (term_df + 0.5))
            denom = freq + K1 * (1.0 - B + B * dl / avgdl)
            total += idf * (freq * (K1 + 1.0)) / denom
        scores.append(total)
    return scores


class KeywordRetriever:
    """默认检索器：读库 → BM25 → 归一化 → 阈值过滤 → Top-K。"""

    def retrieve(self, question: str, top_k: int | None = None) -> dict:
        start = CLOCK()

        # 1. 总开关：关闭时不查库、不分词、不计算
        if not settings.rag_enabled:
            return _result("disabled", detail="RAG 已关闭", start=start)

        try:
            timeout = settings.rag_timeout_seconds
            threshold = settings.rag_score_threshold
            k = top_k if top_k is not None else settings.rag_top_k

            # 2. 读库（固定 SQL + LIMIT）
            with connection() as conn:
                with conn.cursor() as cursor:
                    cursor.execute(_SQL, (settings.rag_candidate_limit,))
                    rows = cursor.fetchall()

            # 超时检查点 1：SQL 返回后
            elapsed = (CLOCK() - start)
            if elapsed > timeout:
                return _result("timeout", detail=f"检索超时 {int(elapsed * 1000)} ms", start=start)

            # 3. 候选数 <= 1：不返回唯一候选
            if len(rows) <= 1:
                return _result("miss", detail="候选不足，无法比较", start=start)

            # 4. 分词（查询与文档同源，复用 chunker.tokenize）
            query_tokens = tokenize(question)
            doc_tokens_list = [_doc_tokens(row) for row in rows]

            # 5. BM25 打分 + 归一化（raw / max）
            raw_scores = _bm25_scores(query_tokens, doc_tokens_list)
            max_raw = max(raw_scores) if raw_scores else 0.0
            if max_raw <= 0:
                return _result("miss", detail="候选与问题无匹配词", start=start)

            ranked = []
            for row, raw in zip(rows, raw_scores):
                ranked.append({
                    "chunk_id": row["id"],
                    "score": float(raw),
                    "normalized_score": float(raw / max_raw),
                    "title": row["title"],
                    "category": row["category"],
                    "content": row["content"],
                })

            # 6. 阈值过滤 + 降序 Top-K
            kept = [h for h in ranked if h["normalized_score"] >= threshold]
            kept.sort(key=lambda h: h["normalized_score"], reverse=True)
            hits = kept[:k]

            # 超时检查点 2：BM25 排序后、返回前
            elapsed = (CLOCK() - start)
            if elapsed > timeout:
                return _result("timeout", detail=f"检索超时 {int(elapsed * 1000)} ms", start=start)

            if not hits:
                return _result("miss", detail=f"无候选达到阈值 {threshold}", start=start)
            return _result("hit", hits=hits, start=start)

        except Exception as exc:  # noqa: BLE001 - 检索失败不能抛到上层
            logger.warning("RAG keyword 检索异常: %s", exc)
            return _result("error", detail=f"{type(exc).__name__}: {str(exc)[:120]}", start=start)


class EmbeddingRetriever:
    """预留占位：不读 embedding 配置、不调接口、不查库。"""

    def retrieve(self, question: str, top_k: int | None = None) -> dict:
        raise NotImplementedError("embedding 检索器未实现，当前使用 keyword 模式")


def _dispatch(retriever_name: str):
    """按配置分发检索器；未知名称回退 keyword。"""
    name = (retriever_name or "").strip().lower()
    if name == "embedding":
        return EmbeddingRetriever()
    return KeywordRetriever()


def retrieve(question: str, top_k: int | None = None) -> dict:
    """对外唯一入口。"""
    return _dispatch(settings.rag_retriever).retrieve(question, top_k)
