"""Contrato de persistência do billing enriquecido (`billing_enriched`)."""

from typing import Protocol
from uuid import UUID

from app.domain.entities.billing_enriched import BillingEnriched


class IBillingEnrichedRepository(Protocol):
    """Grava e lê as linhas enriquecidas de um relatório.

    Toda leitura e exclusão filtra por `user_id`. O enriquecimento é idempotente:
    apaga as linhas do relatório e regrava.
    """

    async def bulk_insert(self, items: list[BillingEnriched]) -> int:
        """Insere em lote e devolve quantas linhas gravou."""
        ...

    async def delete_by_report(self, report_id: UUID, user_id: UUID) -> int:
        """Apaga as linhas do relatório do usuário; devolve quantas."""
        ...

    async def list_by_report(
        self,
        report_id: UUID,
        user_id: UUID,
        *,
        limit: int = 100,
        offset: int = 0,
    ) -> list[BillingEnriched]:
        """Página das linhas do relatório do usuário, em ordem determinística.

        A ordem (custo desc, depois desempate total) precisa ser estável: ela decide
        a ordem de montagem dos pools e, com isso, o payload da análise.
        """
        ...
