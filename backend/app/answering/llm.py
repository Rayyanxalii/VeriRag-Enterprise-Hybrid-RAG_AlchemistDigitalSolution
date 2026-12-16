"""Thin wrapper around the Groq API: structured JSON output, rate limits and error handling.

This is the only file that knows about Groq. To switch provider, replace this class.
"""

import logging
import math
import time
from typing import TypeVar

import groq
from pydantic import BaseModel, ConfigDict, ValidationError

from app.errors import LLMError, LLMRateLimitError
from app.models import TokenUsage

logger = logging.getLogger(__name__)

_MAX_ATTEMPTS = 3
_MAX_OUTPUT_TOKENS = 2000
_DEFAULT_WAIT_SECONDS = 5.0


class StrictSchema(BaseModel):
    """Base for LLM output. Groq's strict mode requires additionalProperties to be false."""

    model_config = ConfigDict(extra="forbid")


Output = TypeVar("Output", bound=StrictSchema)


class LLMClient:
    def __init__(self, api_key: str, max_wait_seconds: float = 8):
        """max_wait_seconds: total waiting time for rate limits per request, before a clear error is raised.

        A web user should not stare at a spinner for a minute; the evaluation script can wait.
        """
        # Retries are handled below, because the SDK's own retries hide long waits from the user.
        self._client = groq.Groq(api_key=api_key, max_retries=0, timeout=45)
        self._max_wait_seconds = max_wait_seconds

    def complete(
        self, model: str, system: str, user: str, schema: type[Output], max_output_tokens: int = _MAX_OUTPUT_TOKENS
    ) -> tuple[Output, TokenUsage]:
        """Ask the model and return a validated object. Usage includes failed attempts."""
        request = _build_request(model, system, user, schema, max_output_tokens)
        usage = TokenUsage()
        waited = 0.0
        attempt = 1  # Counts real failures. Waiting for a rate limit is not a failure.
        while True:
            is_last = attempt == _MAX_ATTEMPTS
            try:
                response = self._client.chat.completions.create(**request)
                if response.usage:
                    usage.add(TokenUsage(response.usage.prompt_tokens, response.usage.completion_tokens))
                return schema.model_validate_json(response.choices[0].message.content or ""), usage
            except groq.RateLimitError as error:
                wait = _retry_after(error)
                if waited + wait > self._max_wait_seconds:
                    raise LLMRateLimitError(math.ceil(wait)) from error
                logger.info("Groq rate limit reached, waiting %.1f seconds", wait)
                time.sleep(wait)
                waited += wait
                continue
            except (groq.AuthenticationError, groq.PermissionDeniedError) as error:
                logger.error("Groq rejected the API key")
                raise LLMError("The AI provider rejected the API key. Please check GROQ_API_KEY.") from error
            except groq.BadRequestError as error:
                # Groq answers 400 when the model produced invalid JSON. A second try usually works.
                if is_last or "json_validate_failed" not in str(error):
                    logger.error("Groq rejected the request: %s", error)
                    raise LLMError("The AI provider could not process this request.") from error
            except (groq.APIConnectionError, groq.InternalServerError, ValidationError) as error:
                logger.warning("Groq attempt %d failed: %s", attempt, type(error).__name__)
                if is_last:
                    raise LLMError("The AI provider is not available right now. Please try again.") from error
                time.sleep(attempt)
            except groq.APIStatusError as error:
                logger.error("Groq error %s: %s", error.status_code, error)
                raise LLMError("The AI provider returned an error. Please try again later.") from error
            attempt += 1
            # With temperature 0 the model would repeat the same invalid output.
            request["temperature"] = 0.3


def _build_request(
    model: str, system: str, user: str, schema: type[StrictSchema], max_output_tokens: int
) -> dict:
    request = {
        "model": model,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        "temperature": 0,
        "max_completion_tokens": max_output_tokens,
        "response_format": {
            "type": "json_schema",
            "json_schema": {"name": schema.__name__, "strict": True, "schema": schema.model_json_schema()},
        },
    }
    if "gpt-oss" in model:
        # Reading an answer out of given text needs little reasoning. "low" saves time and tokens.
        request["reasoning_effort"] = "low"
    elif "qwen" in model:
        request["reasoning_effort"] = "none"
    return request


def _retry_after(error: groq.RateLimitError) -> float:
    try:
        return max(float(error.response.headers["retry-after"]), 0.5)
    except (KeyError, ValueError):
        return _DEFAULT_WAIT_SECONDS
