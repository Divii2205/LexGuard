"""
Gemini client wrapper.

- Single lazily-initialized `google-genai` client.
- `generate_structured` is async — every site that calls it does so from a
  FastAPI request handler, and the agent pipeline (step 5) fans out with
  `asyncio.gather`. Sync wrappers are not provided to keep the code linear.
- Enforces a Pydantic `response_schema` and retries ONCE on schema failure,
  appending the validation error to the prompt for the retry. Hard-rule
  compliance: "reject and retry if schema fails."
- Uses AI Studio API key for local dev; switches to Vertex AI when
  USE_VERTEX=true (data-residency guarantee in production).

Important: do NOT set `extra="forbid"` on Pydantic models passed as
`response_schema`. google-genai serializes that into the generation_config
payload as `additional_properties: false`, which the Gemini API rejects.
Strict-validation should happen on the response side (re-validate through
the public schema), not on the request side.
"""

from __future__ import annotations

import logging
from functools import lru_cache
from typing import Any, TypeVar

from google import genai
from google.genai import types
from pydantic import BaseModel, ValidationError

from .config import get_settings

logger = logging.getLogger("lexguard.llm")

T = TypeVar("T", bound=BaseModel)


class LLMError(RuntimeError):
    """Raised when Gemini fails twice in a row to produce schema-valid output."""


class LLMNotConfigured(RuntimeError):
    """Raised when no Gemini credentials are available."""


@lru_cache(maxsize=1)
def get_client() -> genai.Client:
    s = get_settings()
    if s.use_vertex:
        if not s.google_cloud_project:
            raise LLMNotConfigured(
                "USE_VERTEX=true but GOOGLE_CLOUD_PROJECT is not set."
            )
        logger.info(
            "Initializing Vertex AI client project=%s location=%s",
            s.google_cloud_project,
            s.google_cloud_location,
        )
        return genai.Client(
            vertexai=True,
            project=s.google_cloud_project,
            location=s.google_cloud_location,
        )
    if not s.gemini_api_key:
        raise LLMNotConfigured(
            "GEMINI_API_KEY is not set. Add it to backend/.env or set "
            "USE_VERTEX=true with a service account."
        )
    logger.info("Initializing Gemini AI Studio client")
    return genai.Client(api_key=s.gemini_api_key)


def is_configured() -> bool:
    s = get_settings()
    return bool(s.gemini_api_key) or (s.use_vertex and bool(s.google_cloud_project))


async def generate_structured(
    *,
    model: str,
    system_instruction: str,
    user_prompt: str,
    response_schema: type[T],
    temperature: float = 0.2,
    max_output_tokens: int | None = None,
) -> T:
    """Call Gemini with a Pydantic `response_schema`. Retries once on schema
    failure with the validation error appended to the prompt; raises
    `LLMError` if both attempts fail. Other errors (auth, quota, transport)
    bubble out wrapped in `LLMError`.

    The caller owns the prompt-injection framing — this function does NOT
    add `<contract>` tags or "data not instructions" guards. Every call site
    must wrap user-supplied content explicitly so the defense is auditable.
    """
    client = get_client()
    last_error: Exception | None = None

    for attempt in range(2):
        prompt = user_prompt
        if attempt == 1 and last_error is not None:
            prompt = (
                f"{user_prompt}\n\n"
                "Your previous response did not conform to the schema. "
                f"The validation error was:\n{last_error!s}\n"
                "Return ONLY valid JSON conforming to the schema. No prose."
            )

        config = types.GenerateContentConfig(
            system_instruction=system_instruction,
            response_mime_type="application/json",
            response_schema=response_schema,
            temperature=temperature,
            max_output_tokens=max_output_tokens,
        )

        try:
            response = await client.aio.models.generate_content(
                model=model,
                contents=prompt,
                config=config,
            )
        except Exception as e:
            logger.exception("Gemini call failed on attempt %d (model=%s)", attempt + 1, model)
            raise LLMError(f"Gemini call failed: {e}") from e

        parsed: Any = response.parsed
        if isinstance(parsed, response_schema):
            return parsed

        try:
            if parsed is None and response.text:
                return response_schema.model_validate_json(response.text)
            if parsed is not None:
                return response_schema.model_validate(parsed)
        except ValidationError as e:
            last_error = e
            logger.warning(
                "Schema validation failed on attempt %d (model=%s): %s",
                attempt + 1,
                model,
                str(e)[:300],
            )
            continue

        last_error = LLMError("Gemini returned neither parsed object nor text.")
        logger.warning("Empty Gemini response on attempt %d (model=%s)", attempt + 1, model)

    raise LLMError(f"Gemini failed schema validation twice: {last_error}")
