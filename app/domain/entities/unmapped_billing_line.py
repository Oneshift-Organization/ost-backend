"""Linha de billing que nenhum degrau da Matching Ladder classificou.

Gravada pelo enriquecimento (tabela `unmapped_billing_lines`) para que a
curadoria veja o que falta no catálogo de regras; a linha continua em
`billing_enriched` com tipo desconhecido, então o custo não some da análise.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any
from uuid import UUID, uuid4


@dataclass(slots=True)
class UnmappedBillingLine:
    """Uma linha não classificada, com o payload bruto para diagnóstico.

    `usage_type` guarda o descritor que foi tentado (não necessariamente a
    coluna `usage_type` do arquivo) e `reason` o motivo (ex.: `no_match_ladder`).
    """

    user_id: UUID
    report_id: UUID
    provider: str
    billing_period: str
    usage_type: str
    reason: str
    raw_payload: dict[str, Any]
    source_line_hash: str
    service_name: str | None = None
    region: str | None = None
    detected_at: datetime | None = None
    id: UUID = field(default_factory=uuid4)
