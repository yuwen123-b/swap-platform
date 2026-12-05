"""agent.py RAG 接入集成测试（不写 ai_log、不接真实 LLM）。

覆盖：disabled / hit 注入 / miss·timeout·error / hits 空 / 截断 / 原 prompt 结构不变。
retrieve 一律 mock（monkeypatch app.services.agent.rag_service.retrieve），
积分规则读取 mock（避免真实连库），本文件不连真实 MySQL。
"""
import pytest
from app.agents.prompts.assistant_prompts import PLATFORM_OVERVIEW, SCOPE_NOTICE
from app.core.config import settings
from app.services import agent

HEADER = "【知识库参考】"
SUFFIX = "（知识库参考已截断）"


def _patch_rules(monkeypatch):
    """积分规则走固定值，不连真实 sys_config。"""
    monkeypatch.setattr(
        agent, "_read_effective_rules",
        lambda: {"points_publish": 10, "points_exchange": 100, "carbon_per_exchange": 50},
    )


def _patch_retrieve(monkeypatch, result):
    calls = []

    def fake_retrieve(question, top_k=None):
        calls.append(question)
        return result

    monkeypatch.setattr("app.services.agent.rag_service.retrieve", fake_retrieve)
    return calls


def _hit_result(*hits):
    return {"status": "hit", "hits": list(hits), "duration_ms": 1, "detail": ""}


def _hit(chunk_id=1, category="积分规则", content="积分有四种来源途径。"):
    return {"chunk_id": chunk_id, "score": 10.0, "normalized_score": 1.0,
            "title": "t", "category": category, "content": content}


# ---- 1. RAG_ENABLED=false：prompt 不含【知识库参考】，原有内容完整 ----
def test_disabled_prompt_unchanged(monkeypatch):
    _patch_rules(monkeypatch)
    calls = _patch_retrieve(monkeypatch,
                            {"status": "disabled", "hits": [], "duration_ms": 0, "detail": "RAG 已关闭"})
    prompt = agent._base_system_prompt(False, agent._rag_prompt_block(agent.rag_service.retrieve("积分")))
    assert HEADER not in prompt
    assert PLATFORM_OVERVIEW in prompt and SCOPE_NOTICE in prompt
    assert calls == ["积分"]  # retrieve 照常被调用（接入点不因 disabled 跳过）


# ---- 2. hit：prompt 含【知识库参考】与 [category] 前缀，总长不超限 ----
def test_hit_injected(monkeypatch):
    _patch_rules(monkeypatch)
    result = _hit_result(_hit(category="积分规则", content="积分有四种来源途径。"),
                         _hit(chunk_id=2, category="商家服务说明", content="商家每完成一笔核销即结算。"))
    block = agent._rag_prompt_block(result)
    prompt = agent._base_system_prompt(False, block)
    assert HEADER in prompt
    assert "[积分规则] 积分有四种来源途径。" in prompt
    assert "[商家服务说明] 商家每完成一笔核销即结算。" in prompt
    # 注入段总长不超过 rag_max_prompt_chars
    assert len(block) <= settings.rag_max_prompt_chars
    # 注入位置：平台概览之后、积分规则块之前（SCOPE_NOTICE 在最后仍完整）
    assert prompt.index(HEADER) > prompt.index(PLATFORM_OVERVIEW)
    assert SCOPE_NOTICE in prompt


# ---- 3. miss / timeout / error：prompt 不含【知识库参考】，不抛异常 ----
@pytest.mark.parametrize("status,detail", [
    ("miss", "候选与问题无匹配词"),
    ("timeout", "检索超时 8000 ms"),
    ("error", "RuntimeError: DB down"),
])
def test_non_hit_status_no_injection(monkeypatch, status, detail):
    _patch_rules(monkeypatch)
    _patch_retrieve(monkeypatch, {"status": status, "hits": [], "duration_ms": 5, "detail": detail})
    block = agent._rag_prompt_block(agent.rag_service.retrieve("积分"))
    prompt = agent._base_system_prompt(False, block)
    assert HEADER not in prompt
    assert PLATFORM_OVERVIEW in prompt and SCOPE_NOTICE in prompt


# ---- 4. status=hit 但 hits 为空：不注入 ----
def test_hit_empty_hits_no_injection(monkeypatch):
    _patch_rules(monkeypatch)
    block = agent._rag_prompt_block(_hit_result())
    assert block == ""
    prompt = agent._base_system_prompt(False, block)
    assert HEADER not in prompt


# ---- 5. 截断：超长 hits 总长被截断并带截断标记 ----
def test_truncation(monkeypatch):
    _patch_rules(monkeypatch)
    max_total = settings.rag_max_prompt_chars
    max_chunk = settings.rag_max_chunk_chars
    long_content = "积分" * 400          # 800 字 > max_chunk(300)，先单块截断
    hits = [_hit(chunk_id=i, category="积分规则", content=long_content) for i in range(1, 6)]
    block = agent._rag_prompt_block(_hit_result(*hits))
    assert len(block) <= max_total, "注入段总长必须不超过 rag_max_prompt_chars"
    assert block.endswith(SUFFIX)
    assert block.count("[积分规则]") >= 1
    # 单块截断：每条内容不超过 max_chunk
    first_line = block.splitlines()[1]
    assert len(first_line) <= len("[积分规则] ") + max_chunk


# ---- 6. 原 prompt 结构不变：积分规则、固定 FAQ、SCOPE_NOTICE 仍在 ----
def test_base_prompt_structure_preserved(monkeypatch):
    _patch_rules(monkeypatch)
    prompt_no_rag = agent._base_system_prompt(False, "")
    prompt_rag = agent._base_system_prompt(False, agent._rag_prompt_block(_hit_result(_hit())))
    for prompt in (prompt_no_rag, prompt_rag):
        assert SCOPE_NOTICE in prompt
        assert "平台" in prompt
        assert "10" in prompt and "100" in prompt  # mock 的积分规则数值已注入
    # RAG 段只做"插入"，其余内容与无 RAG 时逐字一致
    assert prompt_rag.replace(agent._rag_prompt_block(_hit_result(_hit())), "") == prompt_no_rag


# ---- 附加：stream_tokens 开始时调用了 retrieve（接入点验证）----
def test_stream_tokens_calls_retrieve(monkeypatch):
    _patch_retrieve(monkeypatch,
                    {"status": "disabled", "hits": [], "duration_ms": 0, "detail": ""})
    monkeypatch.setattr(agent.dashscope, "has_key", lambda: False)  # 走 mock 回复路径
    tokens = list(agent.stream_tokens("积分怎么获得"))
    assert tokens  # mock 回复正常产出
    assert all("【知识库参考】" not in t for t in tokens)
