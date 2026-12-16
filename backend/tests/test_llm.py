import groq
import httpx
import pytest

from app.answering.llm import LLMClient
from app.answering.prompts import Verification
from app.errors import LLMError, LLMRateLimitError

GOOD = {
    "id": "1", "object": "chat.completion", "created": 1, "model": "m",
    "choices": [{"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": '{"verdicts": []}'}}],
    "usage": {"prompt_tokens": 10, "completion_tokens": 2, "total_tokens": 12},
}


def client_with(monkeypatch, *responses: httpx.Response) -> LLMClient:
    queue = list(responses)
    client = LLMClient("key", max_wait_seconds=8)
    transport = httpx.MockTransport(lambda request: queue.pop(0))
    client._client = groq.Groq(api_key="key", max_retries=0, http_client=httpx.Client(transport=transport))
    monkeypatch.setattr("app.answering.llm.time.sleep", lambda seconds: None)
    return client


def rate_limited(seconds: str) -> httpx.Response:
    return httpx.Response(429, headers={"retry-after": seconds}, json={"error": {"message": "slow down"}})


def complete(client: LLMClient):
    return client.complete("openai/gpt-oss-20b", "system", "user", Verification)


def test_short_rate_limit_is_waited_out(monkeypatch):
    output, usage = complete(client_with(monkeypatch, rate_limited("2"), httpx.Response(200, json=GOOD)))
    assert output.verdicts == []
    assert usage.prompt_tokens == 10


def test_long_rate_limit_fails_fast_and_reports_the_wait(monkeypatch):
    with pytest.raises(LLMRateLimitError) as error:
        complete(client_with(monkeypatch, rate_limited("42")))
    assert error.value.retry_after_seconds == 42


def test_wrong_api_key_gives_a_clear_message(monkeypatch):
    with pytest.raises(LLMError, match="GROQ_API_KEY"):
        complete(client_with(monkeypatch, httpx.Response(401, json={"error": {"message": "no"}})))


def test_invalid_model_output_is_retried(monkeypatch):
    broken = {**GOOD, "choices": [{**GOOD["choices"][0], "message": {"role": "assistant", "content": "oops"}}]}
    output, usage = complete(
        client_with(monkeypatch, httpx.Response(200, json=broken), httpx.Response(200, json=GOOD))
    )
    assert output.verdicts == []
    assert usage.prompt_tokens == 20  # Failed attempts cost tokens too.
