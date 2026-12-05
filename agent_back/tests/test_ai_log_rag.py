"""第 6 步：RAG 检索元数据写入 ai_log 的测试。

覆盖：hit / miss / timeout / error / disabled / 工具分支未注入 / 写日志异常。
分两层验证：
1. ai.py _rag_log_kwargs：trace -> ai_log 字段的映射（纯函数）；
2. agent_stream 完整流：mock agent.stream_tokens + mock ai_log connection，
   捕获真实 log_ai_call 执行的 INSERT 参数（不连真实库）。
"""
import asyncio
import json

import pytest
from conftest import FakeCursor, make_connection

from app.api.v1 import ai as ai_api
from app.core.config import settings
from app.services import agent


# ---- 造数工具 ----

def _hit_result(chunk_id=101, score=12.34567, normalized=0.87654, title="积分的四种来源"):
    return {
        "status": "hit",
        "hits": [{
            "chunk_id": chunk_id,
            "score": score,
            "normalized_score": normalized,
            "title": title,
            "category": "积分规则",
            "content": "正文不应写入日志" + "x" * 300,
        }],
        "duration_ms": 42,
        "detail": "",
    }


def _status_result(status, detail=""):
    return {"status": status, "hits": [], "duration_ms": 7, "detail": detail}


def _patch_log_db(monkeypatch):
    """mock ai_log 模块的 connection，返回捕获 INSERT 参数的 cursor。"""
    cursor = FakeCursor()
    monkeypatch.setattr("app.services.ai_log.connection", make_connection(cursor))
    return cursor


def _patch_agent_stream(monkeypatch, fill_trace):
    """mock agent.stream_tokens：产出 2 个 token 并按 fill_trace 填充 rag_trace。"""
    def fake_stream(question, lang="zh", user_id=None, rag_trace=None):
        yield "回答片段一，"
        if rag_trace is not None:
            fill_trace(rag_trace)
        yield "回答片段二"

    monkeypatch.setattr(agent, "stream_tokens", fake_stream)


def _run_stream(question="积分怎么获得", user_id=1):
    """直接迭代 agent_stream 返回的 StreamingResponse body，收集 SSE 帧。

    Starlette 会把同步生成器包装为异步迭代器（iterate_in_threadpool），
    故用 asyncio 收集；产出为 bytes，统一解码为 str。
    """
    response = ai_api.agent_stream(question=question, user_id=user_id)

    async def _collect():
        out = []
        async for chunk in response.body_iterator:
            out.append(chunk.decode("utf-8") if isinstance(chunk, bytes) else str(chunk))
        return out

    return asyncio.run(_collect())


def _insert_params(cursor):
    """取最后一条 ai_log INSERT 的参数（按列名展开）。"""
    sql, params = [e for e in cursor.executed if e[0].startswith("INSERT INTO ai_log")][-1]
    cols = ["api_name", "request_body", "response_body", "status", "duration_ms",
            "error_msg", "rag_status", "rag_duration_ms", "rag_chunk_ids", "rag_detail"]
    return dict(zip(cols, params))


# ---- 1. _rag_log_kwargs 纯函数映射 ----

def test_kwargs_hit():
    kw = ai_api._rag_log_kwargs({"rag_result": _hit_result(), "injected": True})
    assert kw["rag_status"] == "hit"
    assert kw["rag_duration_ms"] == 42
    assert kw["rag_detail"] is None
    # 修正 1：显式 json.dumps -> 返回的是 JSON 字符串
    assert isinstance(kw["rag_chunk_ids"], str)
    chunks = json.loads(kw["rag_chunk_ids"])
    assert len(chunks) == 1
    entry = chunks[0]
    assert set(entry) == {"chunk_id", "score", "raw", "title"}
    assert entry["chunk_id"] == 101
    assert entry["score"] == 0.8765          # normalized 保留 4 位
    assert entry["raw"] == 12.35             # raw 保留 2 位
    assert entry["title"] == "积分的四种来源"
    assert "正文不应写入日志" not in kw["rag_chunk_ids"]


def test_kwargs_non_hit():
    for status, detail in [("miss", "无候选达到阈值 0.65"),
                           ("timeout", "检索超时 8001 ms"),
                           ("error", "RuntimeError: DB down")]:
        kw = ai_api._rag_log_kwargs({"rag_result": _status_result(status, detail), "injected": False})
        assert kw["rag_status"] == status
        assert json.loads(kw["rag_chunk_ids"]) == []
        assert kw["rag_duration_ms"] == 7
        assert kw["rag_detail"] == detail


def test_kwargs_disabled():
    kw = ai_api._rag_log_kwargs({"rag_result": _status_result("disabled", ""), "injected": False})
    assert kw["rag_status"] == "disabled"
    assert kw["rag_detail"] == "RAG 已关闭"
    assert json.loads(kw["rag_chunk_ids"]) == []


def test_kwargs_tool_branch_hit():
    # 工具分支未注入 -> detail=工具分支未注入（branch='tool'）
    kw = ai_api._rag_log_kwargs({"rag_result": _hit_result(), "injected": False,
                                 "branch": "tool"})
    assert kw["rag_status"] == "hit"
    assert kw["rag_detail"] == "工具分支未注入"
    assert len(json.loads(kw["rag_chunk_ids"])) == 1


def test_kwargs_llm_degraded_hit():
    # 普通对话分支 LLM 降级未注入 -> detail=LLM调用失败未注入（branch='chat'）
    kw = ai_api._rag_log_kwargs({"rag_result": _hit_result(), "injected": False,
                                 "branch": "chat"})
    assert kw["rag_status"] == "hit"
    assert kw["rag_detail"] == "LLM调用失败未注入"


def test_kwargs_empty_trace():
    assert ai_api._rag_log_kwargs({}) == {}


# ---- 2. agent_stream 完整流：真实 log_ai_call + mock DB ----

def test_stream_hit_logged(monkeypatch):
    cursor = _patch_log_db(monkeypatch)
    _patch_agent_stream(monkeypatch, lambda t: t.update(
        {"rag_result": _hit_result(), "injected": True}))
    frames = _run_stream()
    assert any("[end_stream]" in f for f in frames)
    row = _insert_params(cursor)
    assert row["api_name"] == "assistant_stream"
    assert row["rag_status"] == "hit"
    assert row["rag_duration_ms"] == 42
    assert row["rag_detail"] is None
    chunks = json.loads(row["rag_chunk_ids"])
    assert chunks[0]["chunk_id"] == 101 and chunks[0]["score"] == 0.8765 and chunks[0]["raw"] == 12.35


def test_stream_miss_logged(monkeypatch):
    cursor = _patch_log_db(monkeypatch)
    _patch_agent_stream(monkeypatch, lambda t: t.update(
        {"rag_result": _status_result("miss", "无候选达到阈值 0.65"), "injected": False}))
    _run_stream()
    row = _insert_params(cursor)
    assert row["rag_status"] == "miss"
    assert json.loads(row["rag_chunk_ids"]) == []
    assert row["rag_detail"] == "无候选达到阈值 0.65"


def test_stream_timeout_logged(monkeypatch):
    cursor = _patch_log_db(monkeypatch)
    _patch_agent_stream(monkeypatch, lambda t: t.update(
        {"rag_result": _status_result("timeout", "检索超时 8001 ms"), "injected": False}))
    _run_stream()
    row = _insert_params(cursor)
    assert row["rag_status"] == "timeout"
    assert row["rag_detail"] == "检索超时 8001 ms"


def test_stream_error_logged(monkeypatch):
    cursor = _patch_log_db(monkeypatch)
    _patch_agent_stream(monkeypatch, lambda t: t.update(
        {"rag_result": _status_result("error", "RuntimeError: DB down"), "injected": False}))
    _run_stream()
    row = _insert_params(cursor)
    assert row["rag_status"] == "error"
    assert row["rag_detail"] == "RuntimeError: DB down"


def test_stream_disabled_logged(monkeypatch):
    cursor = _patch_log_db(monkeypatch)
    _patch_agent_stream(monkeypatch, lambda t: t.update(
        {"rag_result": _status_result("disabled"), "injected": False}))
    _run_stream()
    row = _insert_params(cursor)
    assert row["rag_status"] == "disabled"
    assert row["rag_detail"] == "RAG 已关闭"


def test_stream_tool_branch_hit_logged(monkeypatch):
    cursor = _patch_log_db(monkeypatch)
    # 模拟工具分支：retrieve 返回 hit，但普通对话分支未执行 -> injected 保持 False，branch=tool
    _patch_agent_stream(monkeypatch, lambda t: t.update(
        {"rag_result": _hit_result(), "injected": False, "branch": "tool"}))
    _run_stream()
    row = _insert_params(cursor)
    assert row["rag_status"] == "hit"
    assert row["rag_detail"] == "工具分支未注入"
    assert len(json.loads(row["rag_chunk_ids"])) == 1
    # 库里 rag_chunk_ids 必须是 JSON 数组（不是被二次编码的字符串）
    assert isinstance(json.loads(row["rag_chunk_ids"]), list)


def test_stream_llm_degraded_hit_logged(monkeypatch):
    cursor = _patch_log_db(monkeypatch)
    # 普通对话分支 LLM 降级：hit 未注入，branch=chat
    _patch_agent_stream(monkeypatch, lambda t: t.update(
        {"rag_result": _hit_result(), "injected": False, "branch": "chat"}))
    _run_stream()
    row = _insert_params(cursor)
    assert row["rag_status"] == "hit"
    assert row["rag_detail"] == "LLM调用失败未注入"


# ---- 3. log_ai_call 抛异常：主流程不崩，end_stream 照常输出 ----

def test_stream_log_failure_not_fatal(monkeypatch):
    def boom(*args, **kwargs):
        raise RuntimeError("ai_log down")

    monkeypatch.setattr(ai_api, "log_ai_call", boom)
    _patch_agent_stream(monkeypatch, lambda t: t.update(
        {"rag_result": _hit_result(), "injected": True}))
    frames = _run_stream()
    assert any("[end_stream]" in f for f in frames), "写日志失败后 end_stream 仍必须输出"
    assert any("回答片段" in f for f in frames), "正文 token 不受写日志失败影响"


# ---- 4. ai_monitor_enabled=False：log_ai_call 直接跳过 ----

def test_monitor_off_skips(monkeypatch):
    cursor = _patch_log_db(monkeypatch)
    monkeypatch.setattr(settings, "ai_monitor_enabled", False)
    _patch_agent_stream(monkeypatch, lambda t: t.update(
        {"rag_result": _hit_result(), "injected": True}))
    _run_stream()
    assert not any(e[0].startswith("INSERT INTO ai_log") for e in cursor.executed)
    monkeypatch.setattr(settings, "ai_monitor_enabled", True)


# ---- 5. 真实 agent.stream_tokens 的 trace 时序（本机 LLM 免费额度耗尽时的降级必须如实记录）----

def _patch_agent_retrieve_hit(monkeypatch):
    monkeypatch.setattr("app.services.agent.rag_service.retrieve",
                        lambda q, top_k=None: _hit_result())


def _force_chat_branch(monkeypatch):
    """禁用三个工具分支判断，强制走普通对话分支（避免模型恢复后走真实工具链）。"""
    monkeypatch.setattr(agent, "_is_item_query_request", lambda q: False)
    monkeypatch.setattr(agent, "_is_amap_request", lambda q: False)
    monkeypatch.setattr(agent, "_is_chart_request", lambda q: False)


def test_agent_mock_path_not_injected(monkeypatch):
    """has_key=False -> 直接走 mock 回复：hit 未注入，trace.injected 必须为 False。"""
    monkeypatch.setattr(agent.dashscope, "has_key", lambda: False)
    _patch_agent_retrieve_hit(monkeypatch)
    _force_chat_branch(monkeypatch)
    t = {}
    tokens = list(agent.stream_tokens("积分怎么获得", rag_trace=t))
    assert tokens
    assert t["rag_result"]["status"] == "hit"
    assert t["injected"] is False, "mock 回复不含知识库参考，不得标已注入"
    assert t["branch"] == "chat"


def test_agent_llm_firstpacket_fail_not_injected(monkeypatch):
    """has_key=True 但 chat_stream 首包前抛异常 -> 降级 mock：injected 必须为 False。"""
    monkeypatch.setattr(agent.dashscope, "has_key", lambda: True)
    _patch_agent_retrieve_hit(monkeypatch)
    _force_chat_branch(monkeypatch)

    def boom(messages):
        raise RuntimeError("403 free quota exhausted")
        yield  # pragma: no cover

    monkeypatch.setattr(agent.dashscope, "chat_stream", boom)
    t = {}
    tokens = list(agent.stream_tokens("积分怎么获得", rag_trace=t))
    assert tokens, "降级 mock 回复仍须产出"
    assert t["injected"] is False, "LLM 首包前失败未实际使用知识库参考，不得标已注入"
    assert t["branch"] == "chat"


def test_agent_llm_success_injected(monkeypatch):
    """chat_stream 正常产出 -> injected 必须为 True。"""
    monkeypatch.setattr(agent.dashscope, "has_key", lambda: True)
    _patch_agent_retrieve_hit(monkeypatch)
    _force_chat_branch(monkeypatch)
    monkeypatch.setattr(agent.dashscope, "chat_stream", lambda messages: iter(["答", "案"]))
    t = {}
    tokens = list(agent.stream_tokens("积分怎么获得", rag_trace=t))
    assert tokens == ["答", "案"]
    assert t["injected"] is True
    assert t["branch"] == "chat"


def test_agent_tool_branch_trace(monkeypatch):
    """走物品查询工具分支 -> trace.branch='tool'、injected=False。"""
    monkeypatch.setattr(agent.dashscope, "has_key", lambda: True)
    _patch_agent_retrieve_hit(monkeypatch)
    monkeypatch.setattr(agent, "_is_item_query_request", lambda q: True)
    monkeypatch.setattr(agent, "_stream_item_query_response",
                        lambda q, en, uid: iter(["工具", "回复"]))
    t = {}
    tokens = list(agent.stream_tokens("找一下附近的电饭煲", rag_trace=t))
    assert tokens == ["工具", "回复"]
    assert t["branch"] == "tool"
    assert t["injected"] is False
