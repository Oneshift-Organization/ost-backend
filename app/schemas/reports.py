"""Respostas de `GET /v1/reports/billing-dashboard`. Valores convertidos para `currency`."""

from decimal import Decimal

from pydantic import BaseModel, ConfigDict


class BillingMetricResponse(BaseModel):
    """Um total agregado: `label` é o provedor, o serviço ou o mês (`YYYY-MM`)."""

    model_config = ConfigDict(frozen=True)

    label: str
    total: Decimal


class BillingDashboardResponse(BaseModel):
    """Custo por provedor, por serviço (top N) e por mês; `total_cost` soma os provedores.

    Todos os valores estão em `currency` (USD). Moedas da fatura sem taxa de câmbio
    conhecida entram sem conversão e são listadas em `currencies_without_rate`.
    """

    model_config = ConfigDict(frozen=True)

    cost_by_provider: list[BillingMetricResponse]
    cost_by_service: list[BillingMetricResponse]
    monthly_trend: list[BillingMetricResponse]
    total_cost: Decimal
    currency: str = "USD"
    currencies_without_rate: list[str] = []
