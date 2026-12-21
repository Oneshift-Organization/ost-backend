"""Contrato das somas do dashboard de billing.

Todas as somas leem `billing_items` do `user_id` informado; `from_period` e
`to_period` são `YYYY-MM`, inclusivos, e `None` não limita o lado.
"""

from decimal import Decimal
from typing import Protocol
from uuid import UUID


class IBillingDashboardRepository(Protocol):
    """Aggregations for billing dashboard metrics."""

    async def sum_by_provider(
        self,
        user_id: UUID,
        from_period: str | None,
        to_period: str | None,
    ) -> list[tuple[str, Decimal]]:
        """Total por provedor, do maior para o menor."""
        ...

    async def sum_by_service(
        self,
        user_id: UUID,
        from_period: str | None,
        to_period: str | None,
        *,
        limit: int | None = None,
    ) -> list[tuple[str, Decimal]]:
        """Total por serviço, do maior para o menor; `limit` corta o top N."""
        ...

    async def sum_by_period(
        self,
        user_id: UUID,
        from_period: str | None,
        to_period: str | None,
    ) -> list[tuple[str, Decimal]]:
        """Total por mês (`YYYY-MM`), em ordem cronológica."""
        ...
