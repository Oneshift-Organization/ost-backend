"""Entrada da ontologia de serviços (tabela `service_ontology`).

Mapeia `(provider, usage_type)` para nome canônico, categoria e tipo de
serviço, com versão e soft-delete (`active`, `deprecated_at`). A classificação
das linhas de billing passou a usar a Matching Ladder
(`sku_classification_rules`); este lookup exato é o modelo anterior.
"""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID


@dataclass(slots=True)
class ServiceOntology:
    """Tradução de um `usage_type` de um provedor para a taxonomia canônica."""

    id: UUID
    provider: str
    usage_type: str
    service_name: str
    category: str
    service_type: str
    confidence: str | None = None
    version: int = 1
    active: bool = True
    deprecated_at: datetime | None = None
    created_at: datetime | None = None
