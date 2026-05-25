from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any, Optional

from openai import OpenAI

from .utils import safe_parse


@dataclass
class ChatResponse:
    text: str
    parsed: Any | None = None


class LLMClient:
    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        default_model: str = "llama4-scout-17b",
    ) -> None:
        self.client = OpenAI(
            api_key=api_key or os.getenv("OPENAI_API_KEY"),
            base_url=base_url or os.getenv("OPENAI_BASE_URL"),
        )
        self.default_model = os.getenv("OPENAI_MODEL", default_model)

    def chat_text(
        self,
        *,
        system: str,
        user: str,
        model: Optional[str] = None,
        temperature: float = 0.2,
    ) -> str:
        response = self.client.chat.completions.create(
            model=model or self.default_model,
            temperature=temperature,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        )
        return response.choices[0].message.content or ""

    def chat_json(
        self,
        *,
        system: str,
        user: str,
        model: Optional[str] = None,
        temperature: float = 0.2,
        repair_context: str = "",
    ) -> Any:
        def _call() -> str:
            return self.chat_text(system=system, user=user, model=model, temperature=temperature)

        raw = _call()
        return safe_parse(raw, repair_callback=_call)
