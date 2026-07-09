"""
Provider AI unificato – supporta Anthropic Claude e Ollama (gratuito, locale).

Uso:
    from app.services.ai_provider import ai_complete, ai_stream

    result = await ai_complete(messages, system="...", max_tokens=2048)
    print(result.text, result.stop_reason)

    async for chunk in ai_stream(messages, system="..."):
        print(chunk, end="")

Configura in .env:
    AI_PROVIDER=ollama          # "ollama" (gratuito) o "anthropic" (API key)
    OLLAMA_BASE_URL=http://localhost:11434
    OLLAMA_MODEL=llama3.1:8b
"""

import json
import logging
from dataclasses import dataclass
from typing import Any, AsyncGenerator

import httpx

from app.config import settings

logger = logging.getLogger(__name__)


@dataclass
class AIResponse:
    text: str
    stop_reason: str


async def ai_complete(
    messages: list[dict[str, str]],
    *,
    system: str | None = None,
    max_tokens: int = 2048,
    model: str | None = None,
    json_mode: bool = False,
) -> AIResponse:
    provider = settings.ai_provider
    if provider == "anthropic":
        return await _anthropic_complete(messages, system=system, max_tokens=max_tokens,
                                         model=model or settings.ai_coach_model)
    return await _ollama_complete(messages, system=system, max_tokens=max_tokens,
                                  model=model or settings.ollama_model, json_mode=json_mode)


async def ai_stream(
    messages: list[dict[str, str]],
    *,
    system: str | None = None,
    max_tokens: int = 2048,
    model: str | None = None,
) -> AsyncGenerator[str, None]:
    provider = settings.ai_provider
    if provider == "anthropic":
        async for chunk in _anthropic_stream(messages, system=system, max_tokens=max_tokens,
                                              model=model or settings.ai_coach_model):
            yield chunk
    else:
        async for chunk in _ollama_stream(messages, system=system, max_tokens=max_tokens,
                                           model=model or settings.ollama_model):
            yield chunk


# ── Ollama (OpenAI-compatible API) ───────────────────────────────────────────

def _ollama_messages(messages: list[dict], system: str | None) -> list[dict]:
    msgs = []
    if system:
        msgs.append({"role": "system", "content": system})
    msgs.extend(messages)
    return msgs


async def _ollama_complete(
    messages: list[dict],
    system: str | None,
    max_tokens: int,
    model: str,
    json_mode: bool = False,
) -> AIResponse:
    url = f"{settings.ollama_base_url}/v1/chat/completions"
    body: dict[str, Any] = {
        "model": model,
        "messages": _ollama_messages(messages, system),
        "max_tokens": max_tokens,
        "temperature": 0.7,
        "stream": False,
    }
    if json_mode:
        body["response_format"] = {"type": "json_object"}

    timeout = httpx.Timeout(180.0, connect=10.0)
    async with httpx.AsyncClient(timeout=timeout) as client:
        try:
            resp = await client.post(url, json=body)
            resp.raise_for_status()
        except httpx.ConnectError:
            raise ConnectionError(
                "Ollama non raggiungibile. Avvialo con: ollama serve\n"
                f"URL: {settings.ollama_base_url}"
            )
        except httpx.HTTPStatusError as e:
            if e.response.status_code == 404:
                raise ConnectionError(
                    f"Modello '{model}' non trovato. Scaricalo con: ollama pull {model}"
                )
            raise

    data = resp.json()
    choice = data["choices"][0]
    text = choice["message"]["content"]
    finish = choice.get("finish_reason", "stop")
    stop_reason = "max_tokens" if finish == "length" else "end_turn"
    return AIResponse(text=text, stop_reason=stop_reason)


async def _ollama_stream(
    messages: list[dict],
    system: str | None,
    max_tokens: int,
    model: str,
) -> AsyncGenerator[str, None]:
    url = f"{settings.ollama_base_url}/v1/chat/completions"
    body = {
        "model": model,
        "messages": _ollama_messages(messages, system),
        "max_tokens": max_tokens,
        "temperature": 0.7,
        "stream": True,
    }

    timeout = httpx.Timeout(180.0, connect=10.0)
    async with httpx.AsyncClient(timeout=timeout) as client:
        try:
            async with client.stream("POST", url, json=body) as resp:
                resp.raise_for_status()
                async for line in resp.aiter_lines():
                    if not line.startswith("data: "):
                        continue
                    payload = line[6:]
                    if payload.strip() == "[DONE]":
                        break
                    try:
                        chunk = json.loads(payload)
                        delta = chunk["choices"][0].get("delta", {})
                        text = delta.get("content", "")
                        if text:
                            yield text
                    except (json.JSONDecodeError, KeyError, IndexError):
                        continue
        except httpx.ConnectError:
            raise ConnectionError(
                "Ollama non raggiungibile. Avvialo con: ollama serve\n"
                f"URL: {settings.ollama_base_url}"
            )


# ── Anthropic Claude ─────────────────────────────────────────────────────────

def _get_anthropic_client():
    import anthropic
    return anthropic.AsyncAnthropic(api_key=settings.anthropic_api_key)


async def _anthropic_complete(
    messages: list[dict],
    system: str | None,
    max_tokens: int,
    model: str,
) -> AIResponse:
    import anthropic
    client = _get_anthropic_client()
    try:
        kwargs: dict[str, Any] = {
            "model": model,
            "max_tokens": max_tokens,
            "messages": messages,
        }
        if system:
            kwargs["system"] = system
        response = await client.messages.create(**kwargs)
        text = response.content[0].text
        stop_reason = "max_tokens" if response.stop_reason == "max_tokens" else "end_turn"
        return AIResponse(text=text, stop_reason=stop_reason)
    except anthropic.APIError as e:
        logger.error("Errore Anthropic API: %s", e)
        raise


async def _anthropic_stream(
    messages: list[dict],
    system: str | None,
    max_tokens: int,
    model: str,
) -> AsyncGenerator[str, None]:
    import anthropic
    client = _get_anthropic_client()
    try:
        kwargs: dict[str, Any] = {
            "model": model,
            "max_tokens": max_tokens,
            "messages": messages,
        }
        if system:
            kwargs["system"] = system
        async with client.messages.stream(**kwargs) as stream:
            async for text in stream.text_stream:
                yield text
    except anthropic.APIError as e:
        logger.error("Errore Anthropic API: %s", e)
        raise
