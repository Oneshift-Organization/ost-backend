"""Novas tentativas e troca de modelo dos clientes HTTP de LLM (Gemini e OpenRouter).

Sem rede: o ``httpx.AsyncClient`` de cada módulo é trocado por um falso que devolve
as respostas programadas, e o ``asyncio.sleep`` do backoff vira no-op.
"""

from __future__ import annotations

import json
from typing import Any

import httpx
import pytest
from pydantic import BaseModel

from app.infrastructure.llm import gemini_client as gemini_module
from app.infrastructure.llm import openrouter_client as openrouter_module
from app.infrastructure.llm.gemini_client import GeminiLLMClient
from app.infrastructure.llm.openrouter_client import OpenRouterLLMClient

_CHAVE = "chave-secreta-de-teste"


class Resposta(BaseModel):
    status: str


class _ClienteFalso:
    """Substitui ``httpx.AsyncClient``: cada ``post`` consome a próxima resposta."""

    chamadas: list[dict[str, Any]]
    respostas: list[httpx.Response]

    def __init__(self, *_args: Any, **_kwargs: Any) -> None:
        pass

    async def __aenter__(self) -> _ClienteFalso:
        return self

    async def __aexit__(self, *_exc: object) -> None:
        return None

    async def post(self, url: str, json: Any = None, headers: Any = None) -> httpx.Response:
        type(self).chamadas.append({"url": url, "headers": headers or {}})
        resposta = type(self).respostas.pop(0)
        resposta.request = httpx.Request("POST", url)
        return resposta


def _instalar(
    monkeypatch: pytest.MonkeyPatch, modulo: Any, respostas: list[httpx.Response]
) -> type:
    falso = type("Falso", (_ClienteFalso,), {"chamadas": [], "respostas": list(respostas)})
    monkeypatch.setattr(modulo.httpx, "AsyncClient", falso)

    async def _sem_espera(_segundos: float) -> None:
        return None

    monkeypatch.setattr(modulo.asyncio, "sleep", _sem_espera)
    return falso


def _gemini_ok() -> httpx.Response:
    corpo = {
        "candidates": [
            {"finishReason": "STOP", "content": {"parts": [{"text": '{"status": "OK"}'}]}}
        ]
    }
    return httpx.Response(200, json=corpo)


def _openrouter_ok() -> httpx.Response:
    corpo = {"choices": [{"message": {"content": json.dumps({"status": "OK"})}}]}
    return httpx.Response(200, json=corpo)


# ---------------------------------------------------------------- Gemini


async def test_gemini_manda_a_chave_no_cabecalho_e_nao_na_url(monkeypatch) -> None:
    falso = _instalar(monkeypatch, gemini_module, [_gemini_ok()])
    cliente = GeminiLLMClient(api_key=_CHAVE, model="principal")

    resultado = await cliente.generate("prompt", Resposta)

    assert resultado.status == "OK"
    chamada = falso.chamadas[0]
    assert _CHAVE not in chamada["url"]
    assert chamada["url"].endswith("/principal:generateContent")
    assert chamada["headers"]["x-goog-api-key"] == _CHAVE


async def test_gemini_429_esgotado_vai_para_o_modelo_de_reserva(monkeypatch) -> None:
    tentativas = gemini_module._MAX_RETRIES + 1
    respostas = [httpx.Response(429) for _ in range(tentativas)] + [_gemini_ok()]
    falso = _instalar(monkeypatch, gemini_module, respostas)
    cliente = GeminiLLMClient(api_key=_CHAVE, model="principal", fallback_model="reserva")

    resultado = await cliente.generate("prompt", Resposta)

    assert resultado.status == "OK"
    urls = [c["url"] for c in falso.chamadas]
    assert sum("/principal:" in u for u in urls) == tentativas
    assert urls[-1].endswith("/reserva:generateContent")


@pytest.mark.parametrize("status", [404, 500, 503])
async def test_gemini_404_e_5xx_trocam_de_modelo_sem_repetir(monkeypatch, status) -> None:
    falso = _instalar(monkeypatch, gemini_module, [httpx.Response(status), _gemini_ok()])
    cliente = GeminiLLMClient(api_key=_CHAVE, model="principal", fallback_model="reserva")

    resultado = await cliente.generate("prompt", Resposta)

    assert resultado.status == "OK"
    assert len(falso.chamadas) == 2
    assert falso.chamadas[1]["url"].endswith("/reserva:generateContent")


@pytest.mark.parametrize("status", [400, 401, 403])
async def test_gemini_erro_de_requisicao_sobe_sem_trocar_de_modelo(monkeypatch, status) -> None:
    falso = _instalar(monkeypatch, gemini_module, [httpx.Response(status)])
    cliente = GeminiLLMClient(api_key=_CHAVE, model="principal", fallback_model="reserva")

    with pytest.raises(httpx.HTTPStatusError) as erro:
        await cliente.generate("prompt", Resposta)

    assert len(falso.chamadas) == 1
    assert _CHAVE not in str(erro.value)


async def test_gemini_todos_os_modelos_falham_levanta_o_ultimo_erro(monkeypatch) -> None:
    _instalar(monkeypatch, gemini_module, [httpx.Response(503), httpx.Response(503)])
    cliente = GeminiLLMClient(api_key=_CHAVE, model="principal", fallback_model="reserva")

    with pytest.raises(httpx.HTTPStatusError) as erro:
        await cliente.generate("prompt", Resposta)

    assert "/reserva:" in str(erro.value)
    assert _CHAVE not in str(erro.value)


def test_gemini_reserva_padrao_nao_e_modelo_aposentado() -> None:
    cliente = GeminiLLMClient(api_key=_CHAVE, model="principal")
    assert cliente._fallback_model != "gemini-1.5-flash"


# ---------------------------------------------------------------- OpenRouter


async def test_openrouter_erro_nao_429_vai_para_o_proximo_modelo_sem_repetir(monkeypatch) -> None:
    falso = _instalar(monkeypatch, openrouter_module, [httpx.Response(401), _openrouter_ok()])
    cliente = OpenRouterLLMClient(api_key=_CHAVE, model="principal")

    resultado = await cliente.generate("prompt", Resposta)

    assert resultado.status == "OK"
    # Uma chamada no principal (sem nova tentativa) e uma no primeiro da reserva
    assert len(falso.chamadas) == 2


async def test_openrouter_429_repete_no_mesmo_modelo(monkeypatch) -> None:
    falso = _instalar(monkeypatch, openrouter_module, [httpx.Response(429), _openrouter_ok()])
    cliente = OpenRouterLLMClient(api_key=_CHAVE, model="principal")

    resultado = await cliente.generate("prompt", Resposta)

    assert resultado.status == "OK"
    assert len(falso.chamadas) == 2


async def test_openrouter_todos_falham_com_401_uma_chamada_por_modelo(monkeypatch) -> None:
    modelos = 1 + len(openrouter_module._FALLBACK_MODELS)
    falso = _instalar(monkeypatch, openrouter_module, [httpx.Response(401) for _ in range(modelos)])
    cliente = OpenRouterLLMClient(api_key=_CHAVE, model="principal")

    with pytest.raises(httpx.HTTPStatusError):
        await cliente.generate("prompt", Resposta)

    assert len(falso.chamadas) == modelos
