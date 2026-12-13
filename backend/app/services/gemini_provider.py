"""Google Gemini Flash provider using the official google-genai async SDK."""
import asyncio
from dataclasses import dataclass, field
import logging
from typing import Any

from google import genai
from google.genai import errors as genai_errors
from google.genai import types

from app.config import get_settings

logger = logging.getLogger("arena360.gemini")

_test_provider_override: Any = None


@dataclass
class GeminiFunctionCall:
    name: str
    args: dict[str, Any] = field(default_factory=dict)


@dataclass
class GeminiTurnResult:
    ok: bool
    text: str = ""
    function_calls: list[GeminiFunctionCall] = field(default_factory=list)
    model_content: Any = None
    model_used: str | None = None
    error_code: str | None = None
    error_message: str | None = None


def set_gemini_provider_for_tests(provider: Any | None) -> None:
    """Inject a mocked Gemini provider in automated tests cleanly."""
    global _test_provider_override
    _test_provider_override = provider


def reset_gemini_provider() -> None:
    global _test_provider_override
    _test_provider_override = None


def _is_transient_api_error(exc: Exception) -> bool:
    if isinstance(exc, (TimeoutError, asyncio.TimeoutError, ConnectionError)):
        return True
    if isinstance(exc, genai_errors.APIError):
        code = getattr(exc, "code", None)
        return code in (429, 500, 502, 503, 504)
    return False


def _classify_error_code(exc: Exception) -> str:
    if isinstance(exc, (TimeoutError, asyncio.TimeoutError)):
        return "timeout"
    if isinstance(exc, genai_errors.APIError):
        code = getattr(exc, "code", None)
        if code == 429:
            return "quota_exceeded"
        if code in (401, 403):
            return "invalid_credentials"
        if code == 404:
            return "model_unavailable"
        return f"upstream_{code or 'error'}"
    return "provider_unavailable"


class GeminiProvider:
    """Bounded async wrapper around google-genai supporting native function calling."""

    async def generate_turn(
        self,
        *,
        contents: list[Any],
        system_instruction: str,
        tool_declarations: list[types.FunctionDeclaration],
    ) -> GeminiTurnResult:
        if _test_provider_override is not None:
            return await _test_provider_override.generate_turn(
                contents=contents,
                system_instruction=system_instruction,
                tool_declarations=tool_declarations,
            )

        settings = get_settings()
        api_key = (settings.gemini_api_key or "").strip()
        if not api_key:
            return GeminiTurnResult(
                ok=False,
                error_code="not_configured",
                error_message="Gemini API key is not configured.",
            )

        model_name = (settings.gemini_model or "gemini-3.5-flash-lite").strip()
        timeout_s = max(5.0, float(settings.gemini_timeout_seconds))
        max_retries = max(0, min(3, int(settings.gemini_max_retries)))

        client = genai.Client(api_key=api_key)
        config = types.GenerateContentConfig(
            system_instruction=system_instruction,
            tools=[types.Tool(function_declarations=tool_declarations)],
            temperature=0.2,
            max_output_tokens=1024,
        )

        last_code = "provider_unavailable"
        for attempt in range(max_retries + 1):
            try:
                response = await asyncio.wait_for(
                    client.aio.models.generate_content(
                        model=model_name,
                        contents=contents,
                        config=config,
                    ),
                    timeout=timeout_s,
                )
                return _parse_gemini_response(response, model_name)
            except Exception as exc:
                last_code = _classify_error_code(exc)
                logger.warning(
                    "Gemini request failed (model=%s, attempt=%s, code=%s).",
                    model_name,
                    attempt + 1,
                    last_code,
                )
                if attempt < max_retries and _is_transient_api_error(exc):
                    await asyncio.sleep(0.75 * (2 ** attempt))
                    continue
                break

        return GeminiTurnResult(
            ok=False,
            model_used=model_name,
            error_code=last_code,
            error_message="AI assistant service is temporarily unavailable.",
        )


def _parse_gemini_response(response: Any, model_name: str) -> GeminiTurnResult:
    candidates = getattr(response, "candidates", None) or []
    if not candidates:
        return GeminiTurnResult(
            ok=False,
            model_used=model_name,
            error_code="empty_response",
            error_message="No response candidate returned.",
        )

    model_content = candidates[0].content
    parts = getattr(model_content, "parts", None) or []
    text_chunks: list[str] = []
    calls: list[GeminiFunctionCall] = []

    for part in parts:
        fc = getattr(part, "function_call", None)
        if fc is not None and getattr(fc, "name", None):
            calls.append(
                GeminiFunctionCall(
                    name=str(fc.name),
                    args=dict(fc.args or {}),
                )
            )
            continue
        txt = getattr(part, "text", None)
        if txt:
            text_chunks.append(txt)

    return GeminiTurnResult(
        ok=True,
        text="\n".join(text_chunks).strip(),
        function_calls=calls,
        model_content=model_content,
        model_used=model_name,
    )


gemini_provider = GeminiProvider()
