"""Groq chat-completions adapter. API key stays server-side."""

import json
import urllib.error
import urllib.request

from app.integrations.ai.base import AIProvider, AIProviderError


class GroqProvider(AIProvider):
    name = "groq"

    def __init__(self, api_key: str, model: str, base_url: str, timeout_seconds: float = 20.0):
        self._api_key = api_key
        self._model = model
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout_seconds

    def generate(self, system_prompt: str, messages: list[dict[str, str]]) -> str:
        body = {
            "model": self._model,
            "temperature": 0.2,
            "max_tokens": 600,
            "messages": [{"role": "system", "content": system_prompt}, *messages],
        }
        # GPT-OSS models on Groq spend tokens on hidden reasoning; keep it light
        # so short cafe answers are not truncated or returned empty.
        if self._model.startswith("openai/gpt-oss"):
            body["reasoning_effort"] = "low"
        request = urllib.request.Request(
            f"{self._base_url}/chat/completions",
            data=json.dumps(body).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {self._api_key}",
                "Content-Type": "application/json",
                "Accept": "application/json",
                # Groq sits behind Cloudflare, which rejects the default "Python-urllib" user agent (403, code 1010).
                "User-Agent": "suji-resto-cafe-backend/1.0",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=self._timeout) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
            raise AIProviderError("AI provider request failed.") from exc

        try:
            content = payload["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise AIProviderError("AI provider returned an unexpected response.") from exc
        if not isinstance(content, str) or not content.strip():
            raise AIProviderError("AI provider returned an empty response.")
        return content.strip()
