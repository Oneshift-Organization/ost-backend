"""Leitura do custo de base por recurso de um billing (RI13)."""

from __future__ import annotations

from typing import Protocol
from uuid import UUID

from app.domain.services.correlacao_inventario import CustosDoBilling


class ILeitorDeCustoPorRecurso(Protocol):
    """Fonte do custo da fatura por `resource_id`, para correlacionar com o inventário.

    A correlação liga cada recurso do inventário ao que ele custou no billing.
    """

    async def custos_por_recurso(self, report_id: UUID, user_id: UUID) -> CustosDoBilling:
        """MUST filtrar por user_id."""
        ...
