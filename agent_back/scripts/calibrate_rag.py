"""第 7 步阈值校准：24 正样本 + 6 负样本 × 7 个阈值，输出对比表。

只读库、不改库、不改配置。通过 monkeypatch settings.rag_score_threshold 逐档评估，
对每个问题跑真实 rag_service.retrieve(top_k=3)，记录：
- Top-3 的 chunk_id / normalized_score / raw_score；
- Top-1 是否命中 expected_knowledge_key；
- 各阈值下的 命中(正样本 Top-1 对) / 未命中(正样本 Top-1 错或无) / 误命中(负样本返回 hit)。

用法（agent_back 目录）：
    .venv/Scripts/python.exe scripts/calibrate_rag.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.core.config import settings  # noqa: E402
from app.db.pool import connection  # noqa: E402
from app.services import rag_service  # noqa: E402
from scripts.probe_rag import QUESTIONS  # noqa: E402

# 6 条负样本：知识库无答案的问题（预期应 miss）
NEGATIVE_QUESTIONS = [
    "今天天气怎么样",
    "股票的走势如何",
    "帮我订一张去北京的机票",
    "附近的快递网点在哪",
    " today 的汇率是多少",
    "讲一个笑话",
]

THRESHOLDS = [0.45, 0.50, 0.55, 0.60, 0.65, 0.70, 0.75]


def load_chunk_key_map() -> dict[int, str]:
    with connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute("SELECT id, knowledge_key FROM rag_knowledge_chunk ORDER BY id")
            return {row["id"]: row["knowledge_key"] for row in cursor.fetchall()}


def collect(key_map: dict[int, str]):
    """对每个问题跑一次 retrieve(top_k=3)，返回明细列表。"""
    details = []
    all_questions = [(q, k, True) for k, q in QUESTIONS.items()]
    all_questions += [(q, None, False) for q in NEGATIVE_QUESTIONS]
    for question, expected, is_positive in all_questions:
        result = rag_service.retrieve(question, top_k=3)
        hits = result["hits"]
        top3 = [
            {"chunk_id": h["chunk_id"], "key": key_map.get(h["chunk_id"], "?"),
             "normalized": round(h["normalized_score"], 4), "raw": round(h["score"], 4)}
            for h in hits
        ]
        top1_ok = bool(hits) and is_positive and top3[0]["key"] == expected
        details.append({
            "question": question, "expected": expected, "positive": is_positive,
            "status": result["status"], "detail": result["detail"],
            "top3": top3, "top1_ok": top1_ok,
        })
    return details


def evaluate(details, threshold: float):
    """按给定阈值重放：用已采集的 raw/normalized 模拟阈值过滤，统计三档指标。

    说明：retrieve 的命中判定是 normalized_score >= threshold，Top-K 截取后再返回；
    此处用同一公式对采集到的 Top-3 重放，等价于在该阈值下重跑（分词/打分不变）。
    """
    hit_pos = miss_pos = false_hit = 0
    for d in details:
        kept = [h for h in d["top3"] if h["normalized"] >= threshold]
        if d["positive"]:
            if kept and kept[0]["key"] == d["expected"]:
                hit_pos += 1
            else:
                miss_pos += 1
        else:
            if kept:
                false_hit += 1
    return hit_pos, miss_pos, false_hit


def main() -> int:
    key_map = load_chunk_key_map()
    if not key_map:
        print("rag_knowledge_chunk 为空，请先 build_rag_index.py --full")
        return 1

    original_threshold = settings.rag_score_threshold
    print(f"库内块数={len(key_map)}  正样本={len(QUESTIONS)}  负样本={len(NEGATIVE_QUESTIONS)}")
    print(f"采集时阈值={original_threshold}（Top-3 采集后按各阈值重放，分词/打分不变）")
    print("=" * 110)

    # 低阈值采集，保证 Top-3 尽量完整（当前 threshold=0.65 可能截断部分）
    settings.rag_score_threshold = 0.0
    details = collect(key_map)
    settings.rag_score_threshold = original_threshold

    # 30 问明细
    print("\n=== 30 问明细（采集阈值 0.0，Top-3）===")
    for i, d in enumerate(details, 1):
        tag = "正" if d["positive"] else "负"
        tops = " | ".join(
            f"#{h['chunk_id']}({h['key'][:20]},n={h['normalized']:.2f},r={h['raw']:.2f})"
            for h in d["top3"]
        ) or "-"
        mark = "✓" if d["top1_ok"] else ("✗" if d["positive"] else "")
        print(f"[{tag}]{mark} {i:02d}. {d['question']}")
        print(f"      期望={d['expected'] or '(负样本:应miss)'}  status={d['status']}  Top3: {tops}")

    # 7 阈值对比
    print("\n" + "=" * 110)
    print("=== 7 阈值对比表（正样本 24 / 负样本 6）===")
    print(f"{'阈值':<8}{'命中(正Top1对)':<16}{'未命中(正)':<14}{'误命中(负hit)':<16}{'准确率':<10}")
    results = {}
    for t in THRESHOLDS:
        hit, miss, false_hit = evaluate(details, t)
        acc = hit / len(QUESTIONS)
        results[t] = (hit, miss, false_hit, acc)
        print(f"{t:<8}{hit:<16}{miss:<14}{false_hit:<16}{acc:<10.3f}")

    # 输出 JSON 供报告生成使用
    out = ROOT / "docs" / "rag_calibration_data.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps({
        "thresholds": {str(t): {"hit": v[0], "miss": v[1], "false_hit": v[2], "acc": v[3]}
                       for t, v in results.items()},
        "details": details,
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n数据已保存: {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
