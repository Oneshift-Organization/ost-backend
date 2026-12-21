"""Linha de billing enriquecida (tabela `billing_enriched`).

Saída de `BuildBillingEnrichedUseCase`: cada `BillingItem` que sobra depois de
filtrar totais e impostos é cruzado com a ontologia de serviços e com o
catálogo de SKUs (Matching Ladder, `docs/sku-matching.md`). É a base que o
agregador de pools e a análise de migração leem.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4

from app.core.exceptions import ValidationError

_CURRENCY_LEN = 3
_PERIOD_LEN = 7


@dataclass(slots=True)
class BillingEnriched:
    """Linha de custo da origem já classificada (tipo, categoria, SKU, papel).

    `cost` é `Decimal` na moeda `currency` (ISO-4217, 3 letras) e `billing_period`
    é `YYYY-MM`; o construtor levanta `ValidationError` se algum não bate.
    `mapping_confidence` é a certeza da classificação e `match_layer` diz qual
    degrau da Matching Ladder casou (`L0`-`L5`, ou `LN` para compromisso).
    `scope` é `line_item` por padrão; o resumo `global_zero` do Cost Explorer
    usa outro valor (`docs/parsers.md`).
    """

    user_id: UUID
    report_id: UUID
    provider: str
    billing_period: str
    service_name: str
    cost: Decimal
    currency: str
    source_line_hash: str
    pricing_source: str
    pricing_confidence: str
    scope: str = "line_item"
    service_type: str | None = None
    category: str | None = None
    usage_type: str | None = None
    region: str | None = None
    usage_amount: Decimal | None = None
    usage_unit: str | None = None
    project_id: str | None = None
    sku_id: str | None = None
    sku_metadata: dict[str, Any] | None = None
    component_type: str = "unclassified"
    mapping_confidence: str | None = None
    match_layer: str | None = None
    # Recurso e fatos medidos que vêm do export detalhado. Sem eles o
    # agregador não sabe quantas instâncias existem nem o shape real.
    resource_id: str | None = None
    attributes: dict[str, Any] | None = None
    created_at: datetime | None = None
    id: UUID = field(default_factory=uuid4)

    def __post_init__(self) -> None:
        if not isinstance(self.cost, Decimal):
            raise ValidationError("cost must be Decimal")
        if not self.currency or len(self.currency) != _CURRENCY_LEN:
            raise ValidationError("currency must be ISO-4217 (3 chars)")
        if not self.billing_period or len(self.billing_period) != _PERIOD_LEN:
            raise ValidationError("billing_period must be YYYY-MM")
