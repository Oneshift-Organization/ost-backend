"""Contrato de persistência das linhas normalizadas de billing (`billing_items`)."""

from typing import Protocol
from uuid import UUID

from app.domain.entities.billing_item import BillingItem


class IBillingItemRepository(Protocol):
    """Repository interface for normalized billing line items."""

    async def bulk_insert(self, items: list[BillingItem]) -> int:
        """Insere em lote e devolve quantas linhas gravou."""
        ...

    async def delete_by_report(self, report_id: UUID, user_id: UUID) -> int:
        """Used for idempotent re-ingestion."""
        ...

    async def count_by_report(self, report_id: UUID, user_id: UUID) -> int:
        """Número de linhas do relatório do usuário."""
        ...

    async def list_by_report(
        self,
        report_id: UUID,
        user_id: UUID,
        *,
        limit: int = 100,
        offset: int = 0,
    ) -> list[BillingItem]:
        """Return items for a report. MUST filter by user_id for isolation."""
        ...
