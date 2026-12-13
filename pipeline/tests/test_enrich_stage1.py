import json

import httpx
import pytest
import respx
from httpx import Response

from pipeline.enrich import DeepSeekClient, LLMUnavailable, Stage1, stage1
from pipeline.sources.base import Item

CHAT_URL = "https://api.deepseek.com/chat/completions"


def _item(i):
    return Item(id=f"arxiv:2610.0000{i}", source="arxiv", type="paper",
                title=f"paper {i}", authors=[], url="u", published_date="d",
                abstract="text to sql")


def _resp(content):
    return Response(200, json={"choices": [{"message": {"content": content}}]})


def _s1(i, score):
    return {"id": f"arxiv:2610.0000{i}", "score": score, "tldr": f"速览{i}",
            "problem": "p", "method": "m", "conclusion": "c", "details": "BIRD"}


@respx.mock
def test_chat_json_parses_plain_json(monkeypatch):
    monkeypatch.setenv("DEEPSEEK_API_KEY", "sk-test")
    respx.post(CHAT_URL).mock(return_value=_resp('{"results": [1]}'))
    assert DeepSeekClient().chat_json("s", "u") == {"results": [1]}


@respx.mock
def test_chat_json_retries_once_on_bad_json(monkeypatch):
    monkeypatch.setenv("DEEPSEEK_API_KEY", "sk-test")
    route = respx.post(CHAT_URL)
    route.side_effect = [_resp("不是 JSON"), _resp('{"ok": true}')]
    assert DeepSeekClient().chat_json("s", "u") == {"ok": True}


@respx.mock
def test_chat_json_raises_after_second_bad_json(monkeypatch):
    monkeypatch.setenv("DEEPSEEK_API_KEY", "sk-test")
    respx.post(CHAT_URL).mock(return_value=_resp("还是不合法"))
    with pytest.raises(ValueError):
        DeepSeekClient().chat_json("s", "u")


def test_chat_json_without_key_raises(monkeypatch):
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    with pytest.raises(LLMUnavailable):
        DeepSeekClient().chat_json("s", "u")


@respx.mock
def test_stage1_parses_and_batches(monkeypatch):
    monkeypatch.setenv("DEEPSEEK_API_KEY", "sk-test")
    payload = json.dumps({"results": [_s1(1, 9), _s1(2, 7)]}, ensure_ascii=False)
    route = respx.post(CHAT_URL)
    route.side_effect = [_resp(payload), _resp('{"results": []}')]
    llm = DeepSeekClient()
    out = stage1(llm, [_item(1), _item(2)], chunk=2)
    assert out["arxiv:2610.00001"] == Stage1(9, "速览1", "p", "m", "c", "BIRD")
    assert out["arxiv:2610.00002"].score == 7
    stage1(llm, [_item(3)], chunk=2)  # 第二批空结果不报错
    assert route.call_count == 2


@respx.mock
def test_stage1_degrades_to_empty_on_http_error(monkeypatch):
    monkeypatch.setenv("DEEPSEEK_API_KEY", "sk-test")
    respx.post(CHAT_URL).mock(return_value=Response(500))
    assert stage1(DeepSeekClient(), [_item(1)]) == {}


@respx.mock
def test_chat_json_parses_fenced_json(monkeypatch):
    monkeypatch.setenv("DEEPSEEK_API_KEY", "sk-test")
    respx.post(CHAT_URL).mock(return_value=_resp('```json\n{"ok": 1}\n```'))
    assert DeepSeekClient().chat_json("s", "u") == {"ok": 1}


@respx.mock
def test_chat_json_wraps_malformed_response_shape(monkeypatch):
    monkeypatch.setenv("DEEPSEEK_API_KEY", "sk-test")
    respx.post(CHAT_URL).mock(return_value=Response(200, json={"error": "oops"}))
    with pytest.raises(ValueError):
        DeepSeekClient().chat_json("s", "u")


def test_stage1_skips_non_iterable_results(monkeypatch):
    class FakeLLM:
        def chat_json(self, system, user):
            return {"results": 3}
    assert stage1(FakeLLM(), [_item(1)]) == {}


@respx.mock
def test_client_strips_env_whitespace(monkeypatch):
    monkeypatch.setenv("DEEPSEEK_API_KEY", "  sk-test\n")
    monkeypatch.setenv("DEEPSEEK_API_URL", " https://api.deepseek.com/ \n")
    monkeypatch.setenv("DEEPSEEK_API_MODEL", " deepseek-chat\n")
    route = respx.post(CHAT_URL).mock(return_value=_resp('{"ok": true}'))
    assert DeepSeekClient().chat_json("s", "u") == {"ok": True}
    assert route.calls[0].request.headers["Authorization"] == "Bearer sk-test"
