"""Contrato de escrita das linhas de billing não classificadas."""

from typing import Protocol
from uuid import UUID

from app.domain.entities.unmapped_billing_line import UnmappedBillingLine


class IUnmappedBillingRepository(Protocol):
    """Grava e limpa as linhas não classificadas de um relatório.

    O enriquecimento é idempotente: apaga as linhas do relatório e regrava.
    """

    async def bulk_insert(self, items: list[UnmappedBillingLine]) -> int:
        """Insere em lote e devolve quantas linhas gravou."""
        ...

    async def delete_by_report(self, report_id: UUID, user_id: UUID) -> int:
        """Apaga as linhas do relatório, filtrando também por `user_id`.

        Devolve quantas linhas apagou.
        """
        ...
