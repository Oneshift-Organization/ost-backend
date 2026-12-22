"""O dashboard converte cada moeda para USD antes de somar.

Antes, R$ 570 e US$ 100 da mesma nuvem viravam um total de 670.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from uuid import uuid4

import pytest

from app.domain.services.currency import FxRate
from app.use_cases.reports.generate_billing_dashboard import (
    GenerateBillingDashboardInput,
    GenerateBillingDashboardUseCase,
)


class _Repo:
    def __init__(self, linhas):
        self._linhas = linhas

    async def sum_by_provider(self, *_):
        return self._linhas["provider"]

    async def sum_by_service(self, *_):
        return self._linhas["service"]

    async def sum_by_period(self, *_):
        return self._linhas["period"]


class _Fx:
    def __init__(self, taxas):
        self._taxas = taxas

    async def get_latest(self, par):
        taxa = self._taxas.get(par)
        return FxRate(par=par, taxa=taxa, data=date(2026, 12, 1), fonte="ecb") if taxa else None


@pytest.mark.asyncio
async def test_brl_vira_usd_antes_de_somar() -> None:
    repo = _Repo(
        {
            "provider": [("aws", "BRL", Decimal("570")), ("aws", "USD", Decimal("100"))],
            "service": [
                ("EC2", "BRL", Decimal("570")),
                ("S3", "USD", Decimal("150")),
                ("EC2", "USD", Decimal("-50")),
            ],
            "period": [("2026-04", "USD", Decimal("100")), ("2026-03", "BRL", Decimal("570"))],
        }
    )
    uc = GenerateBillingDashboardUseCase(repo, _Fx({"BRL/USD": Decimal("5.70")}))

    saida = await uc.execute(GenerateBillingDashboardInput(user_id=uuid4(), top_services_limit=1))

    assert saida.currency == "USD"
    assert saida.currencies_without_rate == []
    assert [(m.label, m.total) for m in saida.cost_by_provider] == [("aws", Decimal("200"))]
    assert saida.total_cost == Decimal("200")
    # top 1 depois da conversão: S3 (150) passa EC2 (100 - 50 = 50)
    assert [(m.label, m.total) for m in saida.cost_by_service] == [("S3", Decimal("150"))]
    assert [m.label for m in saida.monthly_trend] == ["2026-03", "2026-04"]


@pytest.mark.asyncio
async def test_moeda_sem_taxa_entra_sem_conversao_e_e_avisada(monkeypatch) -> None:
    repo = _Repo({"provider": [("oci", "JPY", Decimal("1000"))], "service": [], "period": []})
    uc = GenerateBillingDashboardUseCase(repo, _Fx({}))

    saida = await uc.execute(GenerateBillingDashboardInput(user_id=uuid4()))

    assert saida.currencies_without_rate == ["JPY"]
    assert saida.total_cost == Decimal("1000")
