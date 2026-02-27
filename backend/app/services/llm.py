"""
Groq LLM client wrapper.
Provides a simple interface for calling the Groq API with JSON mode support.
"""

import json
import logging
from groq import Groq
from app.config.settings import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


def get_client() -> Groq:
    """Get a configured Groq client."""
    if not settings.GROQ_API_KEY:
        raise ValueError("GROQ_API_KEY is not set. Add it to your .env file.")
    return Groq(api_key=settings.GROQ_API_KEY)


def call_llm(
    prompt: str,
    system_prompt: str = "You are a precise data extraction and analysis assistant.",
    temperature: float = 0.1,
    json_mode: bool = False,
    max_retries: int = 3,
) -> str:
    """
    Call the Groq LLM and return the response text.

    Args:
        prompt: User prompt to send
        system_prompt: System instruction
        temperature: Creativity level (0.0 = deterministic)
        json_mode: If True, enforce JSON output format
        max_retries: Number of retry attempts on failure

    Returns:
        Response text from the LLM
    """
    client = get_client()

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": prompt},
    ]

    kwargs = {
        "model": settings.GROQ_MODEL,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": 4096,
    }

    if json_mode:
        kwargs["response_format"] = {"type": "json_object"}

    last_error = None
    for attempt in range(max_retries):
        try:
            response = client.chat.completions.create(**kwargs)
            content = response.choices[0].message.content.strip()
            logger.info(f"LLM response (attempt {attempt + 1}): {content[:200]}...")
            return content
        except Exception as e:
            last_error = e
            logger.warning(f"LLM call failed (attempt {attempt + 1}/{max_retries}): {e}")

    raise RuntimeError(f"LLM call failed after {max_retries} attempts: {last_error}")


def call_llm_json(
    prompt: str,
    system_prompt: str = "You are a precise data extraction assistant. Always respond with valid JSON.",
    temperature: float = 0.0,
    max_retries: int = 3,
) -> dict:
    """
    Call LLM with JSON mode and parse the response.

    Returns:
        Parsed JSON dictionary
    """
    raw = call_llm(
        prompt=prompt,
        system_prompt=system_prompt,
        temperature=temperature,
        json_mode=True,
        max_retries=max_retries,
    )

    # Try to parse JSON
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        # Try to extract JSON from markdown code blocks
        import re
        json_match = re.search(r'```(?:json)?\s*([\s\S]*?)```', raw)
        if json_match:
            return json.loads(json_match.group(1).strip())
        raise ValueError(f"Failed to parse LLM response as JSON: {raw[:500]}")
