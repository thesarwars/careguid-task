"""Claude client for invoice extraction (structured JSON output, refusal fallback, prompt caching)."""

import json
import logging
import time
from dataclasses import dataclass

import anthropic
from django.conf import settings
from pydantic import ValidationError

from .errors import ExtractionError
from .prompts import PROMPT_VERSION, SYSTEM_PROMPT, build_user_message
from .schema import EXTRACTION_JSON_SCHEMA, ExtractionResponse

logger = logging.getLogger(__name__)

FALLBACK_BETA = "server-side-fallback-2026-07-01"


@dataclass
class LLMResult:
    response: ExtractionResponse
    model: str
    input_tokens: int
    output_tokens: int
    cache_read_tokens: int
    latency_ms: int
    request_id: str | None
    fell_back: bool


_client: anthropic.Anthropic | None = None


def get_client() -> anthropic.Anthropic:
    global _client
    if _client is None:
        # Credentials resolve from ANTHROPIC_API_KEY (api/.env) or an `ant auth login` profile.
        kwargs = {"api_key": settings.ANTHROPIC_API_KEY} if settings.ANTHROPIC_API_KEY else {}
        _client = anthropic.Anthropic(timeout=settings.LLM_TIMEOUT_SECONDS, max_retries=3, **kwargs)
    return _client


def llm_available() -> bool:
    return bool(settings.ANTHROPIC_API_KEY) and settings.LLM_ENABLED


def extract_with_claude(pages: list[tuple[int, str]], document_name: str) -> LLMResult:
    """Send one window of pages to Claude and return validated invoices."""
    started = time.monotonic()
    try:
        with get_client().beta.messages.stream(
            model=settings.ANTHROPIC_MODEL,
            max_tokens=settings.LLM_MAX_TOKENS,
            betas=[FALLBACK_BETA],
            fallbacks="default",
            system=[{"type": "text", "text": SYSTEM_PROMPT, "cache_control": {"type": "ephemeral"}}],
            output_config={
                "effort": settings.LLM_EFFORT,
                "format": {"type": "json_schema", "schema": EXTRACTION_JSON_SCHEMA},
            },
            messages=[{"role": "user", "content": build_user_message(pages, document_name)}],
        ) as stream:
            message = stream.get_final_message()
    except anthropic.BadRequestError as exc:
        raise ExtractionError(f"LLM rejected the request: {exc.message}") from exc
    except (anthropic.AuthenticationError, anthropic.PermissionDeniedError) as exc:
        raise ExtractionError("LLM credentials are missing or invalid.") from exc
    except anthropic.RateLimitError as exc:
        raise ExtractionError("LLM rate limit reached.", retryable=True) from exc
    except anthropic.APIStatusError as exc:
        raise ExtractionError(f"LLM API error ({exc.status_code}).", retryable=exc.status_code >= 500) from exc
    except anthropic.APIConnectionError as exc:
        raise ExtractionError("Could not reach the LLM API.", retryable=True) from exc

    if message.stop_reason == "refusal":
        category = getattr(message.stop_details, "category", None) if message.stop_details else None
        raise ExtractionError(f"The model declined to process this document (category: {category}).")
    if message.stop_reason == "max_tokens":
        raise ExtractionError("LLM output was truncated (max_tokens); the window is too large.", retryable=False)

    text = next((b.text for b in message.content if b.type == "text"), "")
    try:
        parsed = ExtractionResponse.model_validate(json.loads(text))
    except (json.JSONDecodeError, ValidationError) as exc:
        raise ExtractionError("LLM returned output that does not match the schema.", retryable=True) from exc

    usage = message.usage
    fell_back = any(getattr(it, "type", "") == "fallback_message" for it in (getattr(usage, "iterations", None) or []))
    result = LLMResult(
        response=parsed,
        model=message.model,
        input_tokens=usage.input_tokens,
        output_tokens=usage.output_tokens,
        cache_read_tokens=getattr(usage, "cache_read_input_tokens", 0) or 0,
        latency_ms=int((time.monotonic() - started) * 1000),
        request_id=getattr(message, "_request_id", None),
        fell_back=fell_back,
    )
    logger.info(
        "extraction pages=%s-%s model=%s in=%s out=%s cache_read=%s %sms",
        pages[0][0], pages[-1][0], result.model, result.input_tokens, result.output_tokens,
        result.cache_read_tokens, result.latency_ms,
    )
    return result


__all__ = ["LLMResult", "PROMPT_VERSION", "extract_with_claude", "llm_available"]
