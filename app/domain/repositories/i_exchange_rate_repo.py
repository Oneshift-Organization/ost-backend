"""Contrato de leitura do câmbio (`exchange_rates`).

Custos de moedas diferentes nunca são comparados sem conversão: a análise
converte tudo para a moeda da análise antes de calcular qualquer delta.
"""

from __future__ import annotations

from typing import Protocol

from app.domain.services.currency import FxRate


class IExchangeRateRepository(Protocol):
    """Fonte das taxas de câmbio por par de moedas."""

    async def get_latest(self, par: str) -> FxRate | None:
        """Taxa mais recente para o par (ex.: 'BRL/USD'), ou None."""
        ...
