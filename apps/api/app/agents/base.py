"""
Provider abstraction for AI agents.

Ported from live-chart's runner-config.ts buildAiAgents() pattern.
The same env-var selection logic, translated to Python.
"""

import json
from abc import ABC, abstractmethod
from typing import Any

import httpx

from app.config import settings


class AIProvider(ABC):
    @abstractmethod
    async def complete(self, system: str, user: str) -> str:
        ...

    async def complete_json(self, system: str, user: str) -> dict[str, Any]:
        raw = await self.complete(system, user)
        # Strip markdown fences if present
        text = raw.strip()
        if text.startswith("```"):
            text = text.split("\n", 1)[1].rsplit("```", 1)[0]
        return json.loads(text)


class AnthropicProvider(AIProvider):
    def __init__(self, api_key: str, model: str = "claude-haiku-4-5-20251001"):
        self._api_key = api_key
        self._model = model

    async def complete(self, system: str, user: str) -> str:
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                "https://api.anthropic.com/v1/messages",
                headers={
                    "x-api-key": self._api_key,
                    "anthropic-version": "2023-06-01",
                    "content-type": "application/json",
                },
                json={
                    "model": self._model,
                    "max_tokens": 2048,
                    "system": system,
                    "messages": [{"role": "user", "content": user}],
                },
                timeout=60,
            )
            resp.raise_for_status()
            return resp.json()["content"][0]["text"]


class GeminiProvider(AIProvider):
    def __init__(self, api_key: str, model: str = "gemini-2.5-flash"):
        self._api_key = api_key
        self._model = model

    async def complete(self, system: str, user: str) -> str:
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"https://generativelanguage.googleapis.com/v1beta/models/{self._model}:generateContent",
                params={"key": self._api_key},
                json={
                    "system_instruction": {"parts": [{"text": system}]},
                    "contents": [{"parts": [{"text": user}]}],
                    "generationConfig": {
                        "maxOutputTokens": 4096,
                        "temperature": 0.1,
                        "responseMimeType": "application/json",
                    },
                },
                timeout=60,
            )
            resp.raise_for_status()
            return resp.json()["candidates"][0]["content"]["parts"][0]["text"]


def build_provider() -> AIProvider:
    """Select AI provider from environment, same as live-chart's buildAiAgents()."""
    provider = settings.ai_provider.lower()
    if provider == "anthropic":
        if not settings.anthropic_api_key:
            raise ValueError("ANTHROPIC_API_KEY is required")
        return AnthropicProvider(settings.anthropic_api_key)
    if provider == "gemini":
        if not settings.gemini_api_key:
            raise ValueError("GEMINI_API_KEY is required")
        return GeminiProvider(settings.gemini_api_key)
    raise ValueError(f"Unknown AI_PROVIDER='{provider}'")
