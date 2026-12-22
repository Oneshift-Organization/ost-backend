"""Contrato das somas do dashboard de billing.

Todas as somas leem `billing_items` do `user_id` informado; `from_period` e
`to_period` são `YYYY-MM`, inclusivos, e `None` não limita o lado. Cada linha é
(rótulo, moeda, total): a soma nunca mistura moedas, quem converte é o use case.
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
    ) -> list[tuple[str, str, Decimal]]:
        """Total por provedor e moeda."""
        ...

    async def sum_by_service(
        self,
        user_id: UUID,
        from_period: str | None,
        to_period: str | None,
    ) -> list[tuple[str, str, Decimal]]:
        """Total por serviço e moeda (o top N é cortado depois da conversão)."""
        ...

    async def sum_by_period(
        self,
        user_id: UUID,
        from_period: str | None,
        to_period: str | None,
    ) -> list[tuple[str, str, Decimal]]:
        """Total por mês (`YYYY-MM`) e moeda."""
        ...
