"""RAG 知识块入库脚本：读 JSON → 切块 → 幂等 upsert 到 rag_knowledge_chunk。

安全设计（默认不写库）：
    无参数          -> dry-run（全量预览，不删孤儿 key）
    --dry-run       -> 显式 dry-run，可与 --category/--full 组合预览
    --category 名称 -> 真写：单类增量（只处理该类条目 + 该类孤儿块清理）
    --full          -> 真写：全量同步（额外删除不在 JSON 里的 key 的所有块）
    --category 与 --full 互斥。

幂等策略：
    按 (knowledge_key, chunk_no) upsert，判断依据为 content_hash 与 enabled 两者：
      - 表中不存在                                     -> INSERT（embedding 三列显式写 NULL）
      - 存在且 content_hash 相同 且 enabled 相同        -> 跳过
      - content_hash 不同 或 enabled 不同               -> UPDATE content/keywords/content_hash/enabled
                                    （updated_at 由表 ON UPDATE CURRENT_TIMESTAMP 自动维护）
      - dry-run 明细区分 update 原因：内容变化 / enabled变化 / 内容+enabled变化
    孤儿块：对每个 key，本次切块数 n，DELETE chunk_no >= n（防条目变短后旧块残留）。
    --full 额外：DELETE 表中不在 JSON 里的 key 的全部块。

事务：整个读+写过程在一个 connection() 内，异常整体回滚，不留半截数据。

本脚本不调 embedding、不接检索、不改 config/表结构；只用 argparse/json/pathlib +
项目内 rag_chunker / pool，不引入新依赖。

用法（在 agent_back 目录下）：
    .venv/Scripts/python.exe scripts/build_rag_index.py                       # dry-run 全量
    .venv/Scripts/python.exe scripts/build_rag_index.py --dry-run --full      # dry-run 全量同步预览
    .venv/Scripts/python.exe scripts/build_rag_index.py --dry-run --category 积分规则
    .venv/Scripts/python.exe scripts/build_rag_index.py --full                # 真写（确认后）
    .venv/Scripts/python.exe scripts/build_rag_index.py --category 积分规则   # 真写（确认后）
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.db.pool import connection  # noqa: E402
from app.services import rag_chunker  # noqa: E402

SOURCE_PATH = ROOT / "data" / "rag_knowledge_source.json"
TABLE = "rag_knowledge_chunk"


# ---------------------------------------------------------------------------
# 工具
# ---------------------------------------------------------------------------
def to_enabled(value: Any) -> int:
    """JSON 里 enabled 是布尔 true/false（也可能是 1/0），统一归一化为 1/0。"""
    if isinstance(value, bool):
        return 1 if value else 0
    if isinstance(value, (int, float)):
        return 1 if value else 0
    return 1  # 缺省视为启用


def load_source() -> list[dict[str, Any]]:
    """读取并校验知识源 JSON。"""
    with SOURCE_PATH.open(encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, list):
        raise ValueError("rag_knowledge_source.json 顶层必须是数组")
    required = {"knowledge_key", "category", "title", "content", "enabled"}
    for i, entry in enumerate(data):
        missing = required - set(entry)
        if missing:
            raise ValueError(f"第 {i} 条缺少字段: {sorted(missing)}")
    return data


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="RAG 知识块入库（默认 dry-run）")
    parser.add_argument(
        "--dry-run", action="store_true",
        help="只打印统计与明细，不写库（默认行为；可与 --category/--full 组合预览）",
    )
    parser.add_argument(
        "--category", metavar="分类名", default=None,
        help="单类增量导入，只处理指定分类的条目（与 --full 互斥）",
    )
    parser.add_argument(
        "--full", action="store_true",
        help="全量同步：处理所有条目，并删除表中不在 JSON 里的 key（与 --category 互斥）",
    )
    args = parser.parse_args(argv)
    if args.category is not None and args.full:
        parser.error("--category 与 --full 不能同时使用")
    # 关键安全默认：既没给 --category 也没给 --full -> 强制 dry-run
    if args.category is None and not args.full:
        args.dry_run = True
    return args


def count_rows(cursor) -> int:
    cursor.execute(f"SELECT COUNT(*) AS c FROM {TABLE}")
    return int(cursor.fetchone()["c"])


def load_existing(cursor) -> dict[str, dict[int, dict[str, Any]]]:
    """一次性读入现有 (knowledge_key -> {chunk_no: {hash, enabled}})。

    enabled 一并读入，供 build_plan 判断「仅 enabled 变化」也需 UPDATE。
    """
    cursor.execute(
        f"SELECT knowledge_key, chunk_no, content_hash, enabled FROM {TABLE}"
    )
    existing: dict[str, dict[int, dict[str, Any]]] = defaultdict(dict)
    for row in cursor.fetchall():
        existing[row["knowledge_key"]][int(row["chunk_no"])] = {
            "hash": row["content_hash"],
            "enabled": int(row["enabled"]),
        }
    return dict(existing)


def build_plan(chunks: list[dict[str, Any]], existing: dict[str, dict[int, dict[str, Any]]]):
    """计算每块的写操作：insert / skip / update，并标注 update 原因。

    判定条件（两者都相同才跳过）：
        old.hash == new.hash AND old.enabled == chunk["enabled"]
    update 原因 detail 区分「内容变化」「enabled变化」「内容+enabled变化」，
    供 dry-run 明细展示。
    """
    plan: list[tuple[dict[str, Any], str, str]] = []
    for chunk in chunks:
        key, no = chunk["knowledge_key"], chunk["chunk_no"]
        old = existing.get(key, {}).get(no)
        new_enabled = chunk["enabled"]
        if old is None:
            op, detail = "insert", ""
        elif old["hash"] == chunk["content_hash"] and old["enabled"] == new_enabled:
            op, detail = "skip", ""
        else:
            op = "update"
            hash_changed = old["hash"] != chunk["content_hash"]
            enabled_changed = old["enabled"] != new_enabled
            if hash_changed and enabled_changed:
                detail = "内容+enabled变化"
            elif hash_changed:
                detail = "内容变化"
            else:
                detail = "enabled变化"
        plan.append((chunk, op, detail))
    return plan


def build_orphan_chunks(chunks, existing):
    """每个 key 本次块数 n，现有 chunk_no >= n 的即为孤儿块。"""
    n_by_key: dict[str, int] = defaultdict(int)
    for chunk in chunks:
        key = chunk["knowledge_key"]
        n_by_key[key] = max(n_by_key[key], chunk["chunk_no"] + 1)
    orphans: list[tuple[str, int]] = []
    for key, n in n_by_key.items():
        for no in sorted(existing.get(key, {})):
            if no >= n:
                orphans.append((key, no))
    return orphans, dict(n_by_key)


# ---------------------------------------------------------------------------
# 打印
# ---------------------------------------------------------------------------
def _mode_banner(args: argparse.Namespace) -> str:
    if args.dry_run:
        return "DRY-RUN（只读预览，绝不写库）"
    if args.full:
        return "真写 · FULL（全量同步 + 孤儿 key 删除）"
    return f"真写 · CATEGORY={args.category}（单类增量）"


def print_report(
    args, entries, selected, chunks, plan, orphans, orphan_keys,
    before, after, enabled_by_key,
):
    N = sum(1 for _, op, _ in plan if op == "insert")
    M = sum(1 for _, op, _ in plan if op == "update")
    K = sum(1 for _, op, _ in plan if op == "skip")
    # update 原因细分统计
    update_details = Counter(detail for _, op, detail in plan if op == "update")
    X = len(orphans)
    Y = len(orphan_keys)
    by_cat = Counter(chunk["category"] for chunk in chunks)

    print("=" * 68)
    print(f"RAG 入库报告  模式：{_mode_banner(args)}")
    print("=" * 68)
    print(f"知识条目数(本次选中) : {len(selected)}")
    print(f"总块数               : {len(chunks)}")
    print(f"新增 N / 更新 M / 跳过 K : {N} / {M} / {K}")
    if update_details:
        print("  更新细分 : " + ", ".join(f"{k}={v}" for k, v in sorted(update_details.items())))
    print(f"清理孤儿块 X / 删除 key Y : {X} / {Y}")
    print(f"库内 COUNT 前 -> 后   : {before} -> {after}")
    print()
    print("--- 按 category 分组的块数 ---")
    for cat, cnt in sorted(by_cat.items()):
        print(f"  {cat:<20} {cnt} 块")
    print()

    # 每条 key 汇总：块数 / 操作类型 / 变化原因
    print("--- 明细表：每条 key（操作类型 / 块数 / 变化原因）---")
    grouped: dict[str, list[tuple[dict[str, Any], str, str]]] = defaultdict(list)
    for chunk, op, detail in plan:
        grouped[chunk["knowledge_key"]].append((chunk, op, detail))
    for key in sorted(grouped):
        items = grouped[key]
        ops = Counter(op for _, op, _ in items)
        details = Counter(d for _, o, d in items if o == "update")
        op_desc = ", ".join(f"{o}={c}" for o, c in sorted(ops.items()))
        detail_desc = ", ".join(f"{d}={c}" for d, c in sorted(details.items())) if details else "-"
        print(f"  {key:<26} 块数={len(items):<2} 操作=[{op_desc}] 变化原因=[{detail_desc}] enabled={enabled_by_key[key]}")

    if args.dry_run:
        print()
        print("--- dry-run 逐块明细（将新增 / 将更新 / 将跳过 / 将删除）---")
        label = {"insert": "将新增", "update": "将更新", "skip": "将跳过"}
        for chunk, op, detail in plan:
            tag = label[op] + (f"({detail})" if op == "update" else "")
            print(f"  [{tag}] {chunk['knowledge_key']}#chunk{chunk['chunk_no']} "
                  f"({chunk['char_count']}字) hash={chunk['content_hash'][:12]}…")
        for key, no in orphans:
            print(f"  [将删除孤儿块] {key}#chunk{no}")
        for key in orphan_keys:
            print(f"  [将删除key] {key}（全部块）")
        if not plan and not orphans and not orphan_keys:
            print("  （无）")

        print()
        if before == after:
            print("✅ dry-run 未写库：COUNT 前后一致（均未执行任何 INSERT/UPDATE/DELETE）。")
        else:
            print("❌ 警告：dry-run 期间 COUNT 发生变化，请立即排查！")
        print(f"   可用分类：{'、'.join(sorted(set(e['category'] for e in entries)))}")
        print("   确认无误后，真写命令见本脚本 docstring（--full / --category）。")
    else:
        print()
        print("✅ 真写完成：上述写操作已在单一事务内执行；若中途异常会整体回滚。")


# ---------------------------------------------------------------------------
# 主流程
# ---------------------------------------------------------------------------
def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    entries = load_source()

    # 分类过滤
    if args.category is not None:
        selected = [e for e in entries if e["category"] == args.category]
        if not selected:
            available = sorted(set(e["category"] for e in entries))
            print(f"错误：分类 '{args.category}' 不存在。可用分类：{'、'.join(available)}")
            return 2
    else:
        selected = list(entries)

    # 用 chunker 切块（唯一入口）
    chunks = rag_chunker.build_all(selected)
    enabled_by_key = {e["knowledge_key"]: to_enabled(e["enabled"]) for e in selected}
    # 把 enabled 注入每块，供 build_plan 纳入「enabled 变化」判断
    for chunk in chunks:
        chunk["enabled"] = enabled_by_key[chunk["knowledge_key"]]

    with connection() as conn:
        with conn.cursor() as cursor:
            before = count_rows(cursor)
            existing = load_existing(cursor)

            plan = build_plan(chunks, existing)
            orphans, n_by_key = build_orphan_chunks(chunks, existing)

            # --full 额外清理：表中不在本次 JSON key 集合里的 key
            orphan_keys: list[str] = []
            if args.full:
                json_keys = set(e["knowledge_key"] for e in selected)
                orphan_keys = sorted(set(existing) - json_keys)

            # 执行写操作（仅非 dry-run）
            if not args.dry_run:
                for chunk, op, _detail in plan:
                    key = chunk["knowledge_key"]
                    enabled = enabled_by_key[key]
                    if op == "insert":
                        # keyword 模式不写向量，embedding 模式接入时改实际值
                        cursor.execute(
                            f"INSERT INTO {TABLE} "
                            "(knowledge_key, category, title, content, chunk_no, "
                            "keywords, content_hash, enabled, "
                            "embedding, embedding_model, embedding_dim) "
                            "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,NULL,NULL,NULL)",
                            (key, chunk["category"], chunk["title"], chunk["content"],
                             chunk["chunk_no"], chunk["keywords"], chunk["content_hash"], enabled),
                        )
                    elif op == "update":
                        cursor.execute(
                            f"UPDATE {TABLE} "
                            "SET content=%s, keywords=%s, content_hash=%s, enabled=%s "
                            "WHERE knowledge_key=%s AND chunk_no=%s",
                            (chunk["content"], chunk["keywords"], chunk["content_hash"],
                             enabled, key, chunk["chunk_no"]),
                        )
                for key, n in n_by_key.items():
                    cursor.execute(
                        f"DELETE FROM {TABLE} WHERE knowledge_key=%s AND chunk_no >= %s",
                        (key, n),
                    )
                for key in orphan_keys:
                    cursor.execute(
                        f"DELETE FROM {TABLE} WHERE knowledge_key=%s", (key,)
                    )

            after = count_rows(cursor)

    print_report(
        args, entries, selected, chunks, plan, orphans, orphan_keys,
        before, after, enabled_by_key,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
