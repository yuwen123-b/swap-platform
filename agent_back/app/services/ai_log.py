import json
import logging
from typing import Any

from app.core.config import settings
from app.db.pool import connection

logger = logging.getLogger(__name__)


def log_ai_call(api_name: str, request_body: Any, response_body: Any = None, status: int = 1,
                duration_ms: int | None = None, error_msg: str | None = None, *,
                rag_status: str | None = None, rag_duration_ms: int | None = None,
                rag_chunk_ids: list | None = None, rag_detail: str | None = None) -> None:
    """记录 AI 接口调用日志，供管理端 AI 监控使用。开关关闭或写库失败时静默跳过。

    rag_* 为可选参数（第 6 步）：未提供时 rag_status 落表默认值 'disabled'，
    其余 rag 列落 NULL；提供时 rag_chunk_ids 序列化为 JSON 数组。
    """
    if not settings.ai_monitor_enabled:
        return
    try:
        req = json.dumps(request_body, ensure_ascii=False, default=str)[:4000] if request_body is not None else None
        resp = json.dumps(response_body, ensure_ascii=False, default=str)[:4000] if response_body is not None else None
        # 上层（ai.py _rag_log_kwargs）已显式 json.dumps 则原样使用，避免二次编码
        # 把 JSON 数组变成字符串；兼容直接传 list 的调用方。
        if isinstance(rag_chunk_ids, str):
            chunk_ids_json = rag_chunk_ids
        elif rag_chunk_ids is not None:
            chunk_ids_json = json.dumps(rag_chunk_ids, ensure_ascii=False)
        else:
            chunk_ids_json = None
        with connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    "INSERT INTO ai_log (api_name, request_body, response_body, status, duration_ms, error_msg, "
                    "rag_status, rag_duration_ms, rag_chunk_ids, rag_detail) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                    (api_name, req, resp, status, duration_ms, error_msg[:500] if error_msg else None,
                     rag_status or "disabled", rag_duration_ms, chunk_ids_json, rag_detail),
                )
    except Exception as exc:  # 日志失败不影响业务
        logger.warning("ai_log 写入失败: %s", exc)
