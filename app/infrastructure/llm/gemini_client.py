"""Cliente do Gemini (Google Generative Language API), o provedor padrão de LLM.

Chamado pelo ``LLMOrchestrator`` para narrar a análise que o backend já
calculou: o modelo recebe o payload em JSON e devolve texto estruturado; nenhum
número sai daqui. Fala HTTP direto com ``generateContent`` (sem SDK), com
temperatura baixa e saída limitada a 16384 tokens.
"""

from __future__ import annotations

import asyncio
import json
import logging
import random
import re
from typing import TYPE_CHECKING, cast

import httpx

from app.core.config import get_settings

if TYPE_CHECKING:
    from pydantic import BaseModel

logger = logging.getLogger(__name__)

GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/models"

_MAX_RETRIES = 5
_HTTP_429 = 429  # Too Many Requests
_BASE_DELAY = 15.0  # seconds
_HTTP_5XX = 500
# 429 esgotado e 404 (modelo aposentado) mudam de modelo; 5xx também.
_TROCA_DE_MODELO = frozenset({_HTTP_429, 404})


class GeminiLLMClient:
    """Real LLM client that calls the Gemini API.

    Sends the full prompt (system instructions + serialized context)
    as a single user message. Expects a valid JSON response matching
    the requested ``response_model``.

    Retries on 429 (rate limit) with exponential backoff + jitter. Quando o
    modelo principal esgota as novas tentativas do 429, responde 404 (modelo
    aposentado ou inexistente) ou erro 5xx, a mesma chamada vai para o modelo de
    reserva (``GEMINI_FALLBACK_MODEL``, cota própria). Erros de requisição ou de
    credencial (400, 401, 403) sobem na hora: trocar de modelo não resolve.

    A chave vai no cabeçalho ``x-goog-api-key``, nunca na URL: a URL aparece na
    mensagem de ``httpx.HTTPStatusError`` e nos logs do httpx.
    """

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        fallback_model: str | None = None,
    ) -> None:
        settings = get_settings()
        self._api_key = api_key or settings.gemini_api_key
        self._model = model or settings.gemini_model
        self._fallback_model = fallback_model or settings.gemini_fallback_model

    async def generate(self, prompt: str, response_model: type[BaseModel]) -> BaseModel:
        """Envia o prompt e valida o JSON da resposta em ``response_model``.

        Levanta ``httpx.HTTPStatusError`` quando a API responde erro em todos os
        modelos tentados (ou na hora, para 400/401/403) e ``ValueError`` quando a
        geração veio cortada ou sem JSON.
        """
        models_to_try = (
            [self._model, self._fallback_model]
            if self._model != self._fallback_model
            else [self._model]
        )
        headers = {"x-goog-api-key": self._api_key}
        payload = self._build_payload(prompt)
        last_exc: Exception | None = None

        for model_name in models_to_try:
            url = f"{GEMINI_BASE_URL}/{model_name}:generateContent"

            for attempt in range(_MAX_RETRIES + 1):
                try:
                    async with httpx.AsyncClient(timeout=120.0) as client:
                        resp = await client.post(url, json=payload, headers=headers)
                        resp.raise_for_status()
                        data = resp.json()

                    text = self._extract_text(data)
                    raw = self._extract_json(text)
                    return response_model(**raw)
                except httpx.HTTPStatusError as exc:
                    last_exc = exc
                    status = exc.response.status_code
                    if status == _HTTP_429 and attempt < _MAX_RETRIES:
                        # Jitter para espalhar as novas tentativas; não é uso criptográfico.
                        delay = _BASE_DELAY * (2 ** attempt) + random.uniform(0, 5)  # noqa: S311
                        if attempt == 0 and model_name != self._model:
                            logger.warning(
                                "rate_limit_429 on fallback model %s, retrying", model_name
                            )
                        await asyncio.sleep(delay)
                        continue
                    if status not in _TROCA_DE_MODELO and status < _HTTP_5XX:
                        raise
                    logger.warning(
                        "gemini_model_failed model=%s status=%d, trying next model",
                        model_name,
                        status,
                    )
                    break

        raise cast("Exception", last_exc)

    def _build_payload(self, prompt: str) -> dict[str, object]:
        return {
            "contents": [
                {
                    "parts": [{"text": prompt}],
                }
            ],
            "generationConfig": {
                "temperature": 0.2,
                "maxOutputTokens": 16384,
            },
        }

    def _extract_text(self, data: dict[str, object]) -> str:
        candidates = cast("list[dict[str, object]]", data.get("candidates", []))
        if not candidates:
            msg = "Gemini returned no candidates"
            raise ValueError(msg)
        finish = candidates[0].get("finishReason")
        if finish and finish != "STOP":
            msg = f"Gemini generation incomplete (finishReason={finish}): response truncated"
            raise ValueError(msg)
        content = cast("dict[str, object]", candidates[0].get("content", {}))
        parts = cast("list[dict[str, object]]", content.get("parts", []))
        if not parts:
            msg = "Gemini returned no parts in candidate content"
            raise ValueError(msg)
        text = cast("str | None", parts[0].get("text"))
        if text is None:
            msg = "Gemini returned no text in first part"
            raise ValueError(msg)
        return text

    def _extract_json(self, text: str) -> dict[str, object]:
        stripped = text.strip()
        if stripped.startswith("{"):
            return cast("dict[str, object]", json.loads(stripped))
        match = re.search(r"```(?:json)?\s*\n?({.*?})\s*\n?```", stripped, re.DOTALL)
        if match:
            return cast("dict[str, object]", json.loads(match.group(1)))
        start = stripped.find("{")
        if start != -1:
            depth = 0
            for i, ch in enumerate(stripped[start:], start):
                if ch == "{":
                    depth += 1
                elif ch == "}":
                    depth -= 1
                    if depth == 0:
                        return cast("dict[str, object]", json.loads(stripped[start : i + 1]))
        msg = f"Could not extract JSON from Gemini response:\n{text[:500]}"
        raise ValueError(msg)
