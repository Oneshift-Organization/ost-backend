"""SKU do catálogo multi-cloud (tabela `cloud_sku_catalog`).

Specs de hardware (vCPUs, RAM) e preço de referência por SKU. Serve à
classificação das linhas de billing (papel do SKU, `component_type`) e ao
`EquivalenceMatcher`, que procura equivalentes por hardware entre provedores.
O preço daqui é de seed/aproximado; preço oficial fica em `CloudPricePoint`.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Any


@dataclass(slots=True)
class CloudSku:
    """Um SKU de um provedor, com specs e preço por `usage_unit`.

    `component_type` é o papel do SKU (core, ram, storage_ssd, database...) e
    substitui regex sobre a descrição; `unclassified` quando não se sabe.
    """

    sku_id: str
    provider: str
    service_name: str
    currency: str
    service_type: str | None = None
    category: str | None = None
    region: str | None = None
    usage_unit: str | None = None
    price_per_unit: Decimal | None = None
    vcpus: Decimal | None = None
    ram_gb: Decimal | None = None
    component_type: str = "unclassified"
    attributes: dict[str, Any] | None = None
    effective_date: datetime | None = None
    collected_at: datetime | None = None
