"""Dashboard de billing: custo por provedor, top serviços e tendência mensal.

O repositório devolve as somas separadas por moeda; aqui cada uma é convertida para a
moeda de análise (USD) antes de juntar, com a mesma regra da análise: taxa mais recente
de `exchange_rates`, senão a do ambiente (`FX_<MOEDA>_USD`). Moeda sem taxa nenhuma
entra sem conversão e aparece em `currencies_without_rate`, para a tela avisar em vez
de mostrar um total que soma real com dólar.
"""

from collections import defaultdict
from dataclasses import dataclass, field
from decimal import Decimal
from uuid import UUID

from app.core.config import get_settings
from app.domain.repositories.i_billing_dashboard_repo import IBillingDashboardRepository
from app.domain.repositories.i_exchange_rate_repo import IExchangeRateRepository
from app.domain.services.currency import ANALYSIS_CURRENCY, FxRate, convert


@dataclass(frozen=True)
class GenerateBillingDashboardInput:
    """Filtro de períodos (inclusivo, opcional) e o tamanho do top de serviços."""

    user_id: UUID
    from_period: str | None = None
    to_period: str | None = None
    top_services_limit: int = 10


@dataclass(frozen=True)
class BillingMetric:
    """Um rótulo (provedor, serviço ou período) e o custo somado, na moeda de análise."""

    label: str
    total: Decimal


@dataclass(frozen=True)
class BillingDashboardOutput:
    """As três séries do dashboard e o custo total do intervalo, em `currency`."""

    cost_by_provider: list[BillingMetric]
    cost_by_service: list[BillingMetric]
    monthly_trend: list[BillingMetric]
    total_cost: Decimal
    currency: str = ANALYSIS_CURRENCY
    currencies_without_rate: list[str] = field(default_factory=list)


class GenerateBillingDashboardUseCase:
    """Soma o billing normalizado do usuário para o dashboard, numa moeda só."""

    def __init__(
        self,
        repo: IBillingDashboardRepository,
        fx_repo: IExchangeRateRepository | None = None,
    ) -> None:
        self._repo = repo
        self._fx_repo = fx_repo

    async def execute(self, payload: GenerateBillingDashboardInput) -> BillingDashboardOutput:
        """Três consultas ao repositório, conversão por moeda e o total por provedor."""
        by_provider = await self._repo.sum_by_provider(
            payload.user_id, payload.from_period, payload.to_period
        )
        by_service = await self._repo.sum_by_service(
            payload.user_id, payload.from_period, payload.to_period
        )
        by_period = await self._repo.sum_by_period(
            payload.user_id, payload.from_period, payload.to_period
        )

        moedas = {moeda for _, moeda, _ in (*by_provider, *by_service, *by_period)}
        taxas = {moeda: await self._taxa(moeda) for moeda in moedas}
        sem_taxa = sorted(m for m, taxa in taxas.items() if taxa is None)

        cost_by_provider = _juntar(by_provider, taxas)
        cost_by_provider.sort(key=lambda m: m.total, reverse=True)
        cost_by_service = _juntar(by_service, taxas)
        cost_by_service.sort(key=lambda m: m.total, reverse=True)
        monthly_trend = sorted(_juntar(by_period, taxas), key=lambda m: m.label)

        total_cost = sum((m.total for m in cost_by_provider), Decimal("0"))

        return BillingDashboardOutput(
            cost_by_provider=cost_by_provider,
            cost_by_service=cost_by_service[: payload.top_services_limit],
            monthly_trend=monthly_trend,
            total_cost=total_cost,
            currencies_without_rate=sem_taxa,
        )

    async def _taxa(self, moeda: str | None) -> FxRate | None:
        """Taxa moeda→USD: tabela primeiro, ambiente depois; None se não houver."""
        origem = (moeda or ANALYSIS_CURRENCY).upper()
        par = f"{origem}/{ANALYSIS_CURRENCY}"
        if origem == ANALYSIS_CURRENCY:
            return FxRate(par=par, taxa=Decimal("1"), fonte="identity")
        if self._fx_repo is not None:
            taxa = await self._fx_repo.get_latest(par)
            if taxa is not None:
                return taxa
        configurada = getattr(
            get_settings(), f"fx_{origem.lower()}_{ANALYSIS_CURRENCY.lower()}", None
        )
        if configurada:
            return FxRate(par=par, taxa=Decimal(str(configurada)), fonte="config")
        return None


def _juntar(
    linhas: list[tuple[str, str, Decimal]], taxas: dict[str, FxRate | None]
) -> list[BillingMetric]:
    """Converte cada (rótulo, moeda, total) e soma por rótulo, preservando a ordem."""
    totais: dict[str, Decimal] = defaultdict(lambda: Decimal("0"))
    for rotulo, moeda, total in linhas:
        taxa = taxas.get(moeda)
        valor = total if taxa is None else convert(total, taxa)
        totais[rotulo] += valor or Decimal("0")
    return [BillingMetric(label=rotulo, total=total) for rotulo, total in totais.items()]
