"""A varredura de jobs órfãos precisa rodar mais de uma vez.

Em dev uma análise ficou "processando" por horas. O deploy trocou o pod no meio
da execução; o pod novo já tinha subido e rodado a varredura do startup quando o
job ainda era recente, e nada mais verificava depois disso.
"""

from __future__ import annotations

import asyncio

import pytest

from app import main


@pytest.mark.asyncio
async def test_varredura_se_repete_enquanto_o_processo_vive(monkeypatch) -> None:
    passadas = 0

    async def uma_passada() -> None:
        nonlocal passadas
        passadas += 1

    async def sem_espera(_segundos: float) -> None:
        if passadas >= 3:
            raise asyncio.CancelledError

    monkeypatch.setattr(main, "_varrer_jobs_travados", uma_passada)
    monkeypatch.setattr(main.asyncio, "sleep", sem_espera)

    with pytest.raises(asyncio.CancelledError):
        await main._varredura_periodica()

    assert passadas == 3


@pytest.mark.asyncio
async def test_falha_num_reaper_nao_impede_o_outro_nem_levanta(monkeypatch) -> None:
    """Se a varredura levantasse, o laço periódico morreria em silêncio."""
    chamadas: list[str] = []

    async def analises_falham() -> int:
        chamadas.append("analises")
        raise RuntimeError("banco fora")

    async def geracoes_ok() -> int:
        chamadas.append("geracoes")
        return 0

    async def envios_ok() -> int:
        chamadas.append("envios")
        return 0

    async def snapshots_ok() -> int:
        return 0

    monkeypatch.setattr(main, "_expirar_jobs_travados", analises_falham)
    monkeypatch.setattr(main, "_expirar_geracoes_travadas", geracoes_ok)
    monkeypatch.setattr(main, "_expirar_envios_travados", envios_ok)
    monkeypatch.setattr(main, "_expurgar_snapshots_do_agente", snapshots_ok)

    await main._varrer_jobs_travados()

    assert chamadas == ["analises", "geracoes", "envios"]


@pytest.mark.asyncio
async def test_ingestao_e_inventario_travados_viram_failed(monkeypatch) -> None:
    """Billing e inventário parados em queued/processing além do limite viram failed.

    Antes não havia varredura para os dois: um restart no meio da ingestão deixava o
    status ativo para sempre.
    """
    comandos = []

    class _Resultado:
        rowcount = 2

    class _Sessao:
        async def execute(self, stmt):
            comandos.append(stmt)
            return _Resultado()

        async def commit(self):
            return None

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_):
            return False

    monkeypatch.setattr(main, "get_sessionmaker", lambda: _Sessao)

    encerrados = await main._expirar_envios_travados()

    assert encerrados == 4
    tabelas = [c.table.name for c in comandos]
    assert tabelas == ["billing_reports", "inventories"]
    for comando in comandos:
        compilado = comando.compile()
        assert "status IN" in str(compilado)
        valores = [v for v in compilado.params.values() if isinstance(v, str)]
        assert "failed" in valores
        assert any("envie o arquivo de novo" in v for v in valores)
