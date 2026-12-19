"""The adapter for Anthropic: the only file in the app that imports the provider SDK.

It turns a gateway request into an Anthropic Messages API call and turns the response,
or the error, back into the gateway's own types. A lint rule in pyproject.toml stops
any other file from importing `anthropic`.
"""

import anthropic
import httpx2

from app.gateway.errors import (
    GatewayError,
    InvalidRequestError,
    ModelAccessError,
    ModelTimeoutError,
    ModelUnavailableError,
)
from app.gateway.tiers import TierPolicy
from app.gateway.types import Message, ProviderReply


class AnthropicProvider:
    def __init__(self, api_key: str | None = None, http_client: httpx2.Client | None = None):
        # With no api_key the SDK finds credentials itself (e.g. ANTHROPIC_API_KEY).
        # http_client is only passed in tests, to fake the provider's HTTP responses.
        self._client = anthropic.Anthropic(api_key=api_key, http_client=http_client)

    def send(
        self,
        policy: TierPolicy,
        *,
        messages: list[Message],
        system: str | None,
        max_tokens: int,
    ) -> ProviderReply:
        # The tier's limits apply to this call only. The SDK does the retrying: it waits
        # longer after each failure (with some randomness) and honours the provider's
        # "retry-after" hint. Permanent errors such as a bad request are never retried.
        client = self._client.with_options(
            timeout=policy.timeout_seconds, max_retries=policy.max_retries
        )
        optional = {"system": system} if system else {}
        try:
            response = client.messages.create(
                model=policy.model,
                max_tokens=max_tokens,
                messages=messages,
                output_config={"effort": policy.effort},
                **optional,
            )
        except TypeError as e:  # the SDK found no API key or other credentials to send
            raise ModelAccessError(
                "no model provider credentials found; set ANTHROPIC_API_KEY"
            ) from e
        except anthropic.APITimeoutError as e:  # our own time limit ran out
            raise ModelTimeoutError("model call timed out") from e
        except anthropic.APIConnectionError as e:  # network failure, no response
            raise ModelUnavailableError("could not reach the model provider") from e
        except anthropic.GatewayTimeoutError as e:  # 504: the provider timed out
            raise ModelTimeoutError(e.message, status_code=e.status_code) from e
        except (
            anthropic.RateLimitError,  # 429
            anthropic.InternalServerError,  # 5xx, including 529 "overloaded"
            anthropic.ConflictError,  # 409, which the SDK also retries
        ) as e:
            raise ModelUnavailableError(e.message, status_code=e.status_code) from e
        except (
            anthropic.BadRequestError,  # 400, including "prompt is too long"
            anthropic.ContentTooLargeError,  # 413
            anthropic.UnprocessableEntityError,  # 422
        ) as e:
            raise InvalidRequestError(e.message, status_code=e.status_code) from e
        except (
            anthropic.AuthenticationError,  # 401
            anthropic.PermissionDeniedError,  # 403
            anthropic.NotFoundError,  # 404, e.g. an unknown model ID
        ) as e:
            raise ModelAccessError(e.message, status_code=e.status_code) from e
        except anthropic.APIStatusError as e:  # any other HTTP error
            if e.status_code == 408:  # request timeout, already retried by the SDK
                raise ModelTimeoutError(e.message, status_code=e.status_code) from e
            if e.status_code == 402:  # billing problem on the account
                raise ModelAccessError(e.message, status_code=e.status_code) from e
            raise GatewayError(e.message, status_code=e.status_code) from e

        # The response is a list of content blocks. Only "text" blocks are the answer;
        # others (e.g. "thinking") are skipped.
        text = "".join(block.text for block in response.content if block.type == "text")
        return ProviderReply(
            text=text,
            stop_reason=response.stop_reason,
            input_tokens=response.usage.input_tokens,
            output_tokens=response.usage.output_tokens,
            request_id=response._request_id,
        )
