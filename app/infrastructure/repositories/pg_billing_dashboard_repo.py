"""Agregações do dashboard de billing (implementa `IBillingDashboardRepository`).

Soma `billing_items.cost` direto no banco, sempre filtrando por `user_id`, e agrupa
também pela moeda: cada linha devolvida é (rótulo, moeda, total), nunca uma soma de
moedas diferentes. A conversão fica com o use case. O período é a string `YYYY-MM`,
então o filtro por faixa funciona por comparação de texto.
"""

from decimal import Decimal
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.database.models.billing_items import BillingItemModel


class PgBillingDashboardRepository:
    """Totais de custo por provedor, serviço e período, separados por moeda."""
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def sum_by_provider(
        self,
        user_id: UUID,
        from_period: str | None,
        to_period: str | None,
    ) -> list[tuple[str, str, Decimal]]:
        """Total por provedor, do maior para o menor."""
        stmt = (
            select(
                BillingItemModel.provider,
                BillingItemModel.currency,
                func.sum(BillingItemModel.cost).label("total"),
            )
            .where(BillingItemModel.user_id == user_id)
            .group_by(BillingItemModel.provider, BillingItemModel.currency)
            .order_by(func.sum(BillingItemModel.cost).desc())
        )
        stmt = _apply_period_filter(stmt, from_period, to_period)
        result = await self._session.execute(stmt)
        return [(row[0], row[1], row[2]) for row in result.all()]

    async def sum_by_service(
        self,
        user_id: UUID,
        from_period: str | None,
        to_period: str | None,
    ) -> list[tuple[str, str, Decimal]]:
        """Total por serviço e moeda, do maior para o menor.

        Sem `limit` aqui: o top N só pode ser cortado depois da conversão, senão um
        serviço cobrado em duas moedas podia ficar de fora pela metade.
        """
        stmt = (
            select(
                BillingItemModel.service,
                BillingItemModel.currency,
                func.sum(BillingItemModel.cost).label("total"),
            )
            .where(BillingItemModel.user_id == user_id)
            .group_by(BillingItemModel.service, BillingItemModel.currency)
            .order_by(func.sum(BillingItemModel.cost).desc())
        )
        stmt = _apply_period_filter(stmt, from_period, to_period)
        result = await self._session.execute(stmt)
        return [(row[0], row[1], row[2]) for row in result.all()]

    async def sum_by_period(
        self,
        user_id: UUID,
        from_period: str | None,
        to_period: str | None,
    ) -> list[tuple[str, str, Decimal]]:
        """Total por mês, em ordem cronológica."""
        stmt = (
            select(
                BillingItemModel.billing_period,
                BillingItemModel.currency,
                func.sum(BillingItemModel.cost).label("total"),
            )
            .where(BillingItemModel.user_id == user_id)
            .group_by(BillingItemModel.billing_period, BillingItemModel.currency)
            .order_by(BillingItemModel.billing_period)
        )
        stmt = _apply_period_filter(stmt, from_period, to_period)
        result = await self._session.execute(stmt)
        return [(row[0], row[1], row[2]) for row in result.all()]


def _apply_period_filter(stmt, from_period: str | None, to_period: str | None):
    if from_period:
        stmt = stmt.where(BillingItemModel.billing_period >= from_period)
    if to_period:
        stmt = stmt.where(BillingItemModel.billing_period <= to_period)
    return stmt
