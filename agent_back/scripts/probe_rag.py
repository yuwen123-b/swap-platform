"""RAG 检索基线探测脚本（第 7 步校准雏形，只读库、不写库）。

用 24 条知识反推 24 个问题（问题集由人工从 title/content 提炼，待审核后用于校准），
逐条调用 rag_service.retrieve(question, top_k=3)，输出：
- 每个问题的 Top-3 chunk_id / title / normalized_score；
- Top-1 / Top-3 是否命中 expected_knowledge_key；
- 汇总：Top-1 命中数/24、Top-3 命中数/24、平均 Top-1 normalized_score。

用法（在 agent_back 目录下）：
    .venv/Scripts/python.exe scripts/probe_rag.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.db.pool import connection  # noqa: E402
from app.services import rag_service  # noqa: E402

# 问题集：knowledge_key -> (问题, 依据)  问题由 title/content 提炼，待审核
QUESTIONS: dict[str, str] = {
    "points_earn_channels": "在这个平台积分有哪些赚取途径",
    "points_audit_timing": "为什么我发布物品了积分还没到账",
    "points_deduct_and_expire": "兑换的核销码过期了积分会退吗",
    "points_level_and_balance": "我怎么查看自己的积分余额和等级",
    "points_recycle_instant": "交给平台回收的积分什么时候到账",
    "category_taxonomy_8": "平台总共有哪几个物品分类",
    "condition_level_0_to_5": "物品成色五级代表什么意思",
    "condition_self_check": "我怎么判断自己的物品是几成新",
    "publish_audit_rules": "发布的物品要符合什么审核标准",
    "photo_recognition_usage": "拍照识别功能怎么帮我自动填表",
    "carbon_two_ledgers": "碳减排量能换算成积分吗",
    "carbon_when_recorded": "碳减排是在什么时候记录的",
    "carbon_meaning": "旧物循环为什么可以减少碳排放",
    "carbon_view_and_rule": "我在哪里能看到碳减排的数据",
    "faq_handover_methods": "平台支持哪几种交接方式",
    "faq_condition_dispute": "收到的物品和描述成色不符怎么办",
    "faq_cancel_exchange": "交换进行到一半想取消怎么办",
    "faq_item_not_approved": "我的物品审核没通过是什么原因",
    "faq_my_item_not_visible": "物品审核通过了为什么别人看不到",
    "merchant_onboarding": "商家想要入驻平台流程是怎样的",
    "merchant_product_management": "商家怎么上下架商品和管理库存",
    "merchant_verify_flow": "商家怎么核销用户出示的核销码",
    "merchant_dashboard": "商家经营看板统计的是哪段时间的数据",
    "merchant_settlement": "平台和商家之间的佣金怎么结算",
}


def load_chunk_key_map() -> dict[int, str]:
    """从真实库读 chunk_id -> knowledge_key 映射（只读）。"""
    with connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute("SELECT id, knowledge_key FROM rag_knowledge_chunk ORDER BY id")
            return {row["id"]: row["knowledge_key"] for row in cursor.fetchall()}


def main() -> int:
    key_map = load_chunk_key_map()
    if not key_map:
        print("rag_knowledge_chunk 为空，请先执行 build_rag_index.py --full")
        return 1

    print(f"库内块数={len(key_map)}  问题数={len(QUESTIONS)}")
    print("=" * 96)

    top1_hits = 0
    top3_hits = 0
    top1_raws: list[float] = []
    rows_out: list[str] = []

    for expected_key, question in QUESTIONS.items():
        result = rag_service.retrieve(question, top_k=3)
        status = result["status"]
        hits = result["hits"]

        hit_keys = [key_map.get(h["chunk_id"], "?") for h in hits]
        top1_ok = bool(hits) and hit_keys[0] == expected_key
        top3_ok = expected_key in hit_keys
        top1_hits += top1_ok
        top3_hits += top3_ok
        if hits:
            top1_raws.append(hits[0]["score"])

        tops = " | ".join(
            f"#{h['chunk_id']}({key_map.get(h['chunk_id'], '?')[:22]},{h['normalized_score']:.2f})"
            for h in hits
        ) or "-"
        mark = "✓" if top1_ok else ("~" if top3_ok else "✗")
        rows_out.append(
            f"[{mark}] {status:<5} {question}\n"
            f"      期望={expected_key}\n      Top3: {tops}"
        )
        if status not in ("hit", "miss"):
            rows_out.append(f"      ⚠ detail={result['detail']}")

    print("\n\n".join(rows_out))
    print("=" * 96)
    avg_raw = sum(top1_raws) / len(top1_raws) if top1_raws else 0.0
    print(f"Top-1 命中 : {top1_hits}/{len(QUESTIONS)}")
    print(f"Top-3 命中 : {top3_hits}/{len(QUESTIONS)}")
    # 注：normalized = raw/max(候选)，Top-1 必为 max，其 normalized_score 恒为 1.0，
    # 该指标无区分度；故改报有区分度的平均 Top-1 raw score。
    print(f"平均 Top-1 raw score : {avg_raw:.3f}（Top-1 normalized_score 按定义恒为 1.0）")
    print(f"✓=Top-1 命中  ~=Top-3 命中  ✗=未命中")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
