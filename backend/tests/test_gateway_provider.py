"""The Anthropic adapter, run against fake HTTP responses (no real API calls).

The real SDK sends each request, so these tests also check its retry behaviour: temporary
errors are retried up to the tier's limit, permanent errors are not retried at all.
"""

import json

import httpx2
import pytest

from app.gateway import (
    GatewayError,
    InvalidRequestError,
    ModelAccessError,
    ModelTimeoutError,
    ModelUnavailableError,
    TierPolicy,
)
from app.gateway.provider import AnthropicProvider

POLICY = TierPolicy(model="claude-haiku-5-5", effort="low", timeout_seconds=5, max_retries=1)
QUESTION = [{"role": "user", "content": "Say pong"}]

SUCCESS_BODY = {
    "id": "msg_test",
    "type": "message",
    "role": "assistant",
    "model": "claude-haiku-5-5",
    "content": [
        {"type": "thinking", "thinking": "", "signature": "sig"},
        {"type": "text", "text": "pong"},
    ],
    "stop_reason": "end_turn",
    "stop_sequence": None,
    "usage": {"input_tokens": 12, "output_tokens": 3},
}


def error_response(status: int, error_type: str) -> httpx2.Response:
    body = {"type": "error", "error": {"type": error_type, "message": f"fake {error_type}"}}
    # A tiny retry-after keeps the SDK's retry wait short in tests.
    return httpx2.Response(status, json=body, headers={"retry-after-ms": "1"})


def provider_answering(*responses: httpx2.Response | Exception):
    """A provider whose HTTP calls get the given responses, in order. Returns (provider, log)."""
    requests: list[httpx2.Request] = []
    queue = list(responses)

    def handler(request: httpx2.Request) -> httpx2.Response:
        requests.append(request)
        next_response = queue.pop(0) if len(queue) > 1 else queue[0]
        if isinstance(next_response, Exception):
            raise next_response
        return next_response

    client = httpx2.Client(transport=httpx2.MockTransport(handler))
    return AnthropicProvider(api_key="test-key", http_client=client), requests


def send(provider: AnthropicProvider, system: str | None = None):
    return provider.send(POLICY, messages=QUESTION, system=system, max_tokens=256)


def test_sends_the_tier_model_and_effort_and_returns_only_the_text() -> None:
    ok = httpx2.Response(200, json=SUCCESS_BODY, headers={"request-id": "req_abc"})
    provider, requests = provider_answering(ok)

    reply = send(provider, system="You are a tutor.")

    sent = json.loads(requests[0].content)
    assert sent["model"] == "claude-haiku-5-5"
    assert sent["output_config"] == {"effort": "low"}
    assert sent["system"] == "You are a tutor."
    assert sent["messages"] == QUESTION
    assert reply.text == "pong"  # the thinking block is skipped
    assert (reply.input_tokens, reply.output_tokens) == (12, 3)
    assert reply.stop_reason == "end_turn"
    assert reply.request_id == "req_abc"


def test_no_system_prompt_is_sent_when_none_is_given() -> None:
    provider, requests = provider_answering(httpx2.Response(200, json=SUCCESS_BODY))
    send(provider)
    assert "system" not in json.loads(requests[0].content)


@pytest.mark.parametrize(
    ("status", "error_type", "expected"),
    [
        (400, "invalid_request_error", InvalidRequestError),
        (413, "request_too_large", InvalidRequestError),
        (401, "authentication_error", ModelAccessError),
        (403, "permission_error", ModelAccessError),
        (404, "not_found_error", ModelAccessError),
        (402, "billing_error", ModelAccessError),
        (418, "unknown_error", GatewayError),  # anything unexpected: the general gateway error
    ],
)
def test_permanent_errors_fail_at_once_without_retrying(status, error_type, expected) -> None:
    provider, requests = provider_answering(error_response(status, error_type))

    with pytest.raises(expected) as caught:
        send(provider)

    assert caught.value.status_code == status
    assert caught.value.temporary is False
    assert len(requests) == 1


@pytest.mark.parametrize(
    ("status", "error_type", "expected"),
    [
        (429, "rate_limit_error", ModelUnavailableError),
        (529, "overloaded_error", ModelUnavailableError),
        (500, "api_error", ModelUnavailableError),
        (504, "timeout_error", ModelTimeoutError),
        (408, "timeout_error", ModelTimeoutError),
        (409, "conflict_error", ModelUnavailableError),
    ],
)
def test_temporary_errors_are_retried_then_raised(status, error_type, expected) -> None:
    provider, requests = provider_answering(error_response(status, error_type))

    with pytest.raises(expected) as caught:
        send(provider)

    assert caught.value.status_code == status
    assert caught.value.temporary is True
    assert len(requests) == 1 + POLICY.max_retries


def test_a_temporary_error_followed_by_success_returns_the_answer() -> None:
    provider, requests = provider_answering(
        error_response(529, "overloaded_error"), httpx2.Response(200, json=SUCCESS_BODY)
    )

    assert send(provider).text == "pong"
    assert len(requests) == 2


def test_a_network_failure_becomes_model_unavailable() -> None:
    provider, _ = provider_answering(httpx2.ConnectError("connection refused"))
    with pytest.raises(ModelUnavailableError):
        send(provider)


def test_running_out_of_time_becomes_model_timeout() -> None:
    provider, _ = provider_answering(httpx2.ReadTimeout("too slow"))
    with pytest.raises(ModelTimeoutError):
        send(provider)


def test_missing_credentials_become_model_access_error(monkeypatch, tmp_path) -> None:
    # Hide every place the SDK could find credentials: env vars and a saved login profile.
    for name in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_PROFILE"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    requests: list[httpx2.Request] = []
    client = httpx2.Client(transport=httpx2.MockTransport(requests.append))
    provider = AnthropicProvider(api_key=None, http_client=client)

    with pytest.raises(ModelAccessError):
        send(provider)

    assert requests == []  # nothing was sent without credentials


def test_every_gateway_error_shares_one_base_class() -> None:
    for error in (InvalidRequestError, ModelAccessError, ModelTimeoutError, ModelUnavailableError):
        assert issubclass(error, GatewayError)
