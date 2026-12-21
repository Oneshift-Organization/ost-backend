"""Contrato do catálogo de SKUs (`cloud_sku_catalog`).

O catálogo grava `provider` em maiúsculas (`AWS`, `GCP`) e o resto do sistema
usa minúsculas; as buscas por provedor não diferenciam maiúsculas.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from decimal import Decimal

from app.domain.entities.cloud_sku import CloudSku


class ICloudSkuRepository(ABC):
    """Leitura do catálogo para classificação e matching; escrita pelos seeds."""

    @abstractmethod
    async def get_by_id(self, provider: str, sku_id: str) -> CloudSku | None:
        """SKU pelo id dentro do provedor, ou `None`."""
        ...

    @abstractmethod
    async def find_equivalents(
        self,
        *,
        provider: str,
        service_type: str,
        min_vcpus: Decimal | None = None,
        min_ram_gb: Decimal | None = None,
        limit: int = 10,
    ) -> list[CloudSku]:
        """SKUs do provedor e tipo com pelo menos o hardware pedido.

        Do mais barato ao mais caro; devolve até `limit` itens.
        """
        ...

    @abstractmethod
    async def list_by_provider(self, provider: str) -> list[CloudSku]:
        """Todos os SKUs do provedor."""
        ...

    @abstractmethod
    async def list_providers(self) -> list[str]:
        """Provedores presentes no catálogo, como gravados."""
        ...

    @abstractmethod
    async def bulk_upsert(self, skus: list[CloudSku]) -> tuple[int, int]:
        """Bulk upsert SKUs. Returns (inserted, updated)."""
