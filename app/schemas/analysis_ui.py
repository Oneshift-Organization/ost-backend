"""Formato antigo da resposta da análise para a tela.

Sem uso no código atual: a resposta vigente é `AnalysisV2Response`
(`schemas/analysis_v2.py`). Mantido como referência do contrato anterior.
"""

from __future__ import annotations

from pydantic import BaseModel, Field


class Flag(BaseModel):
    """Alerta exibido na tela, agrupado por área de impacto."""

    code: str
    message: str
    impact_area: str = "operations"


class SavingsSummary(BaseModel):
    """Resumo de economia mensal em USD."""

    total_monthly_savings_usd: float
    percentage_reduction: float
    payback_period_months: int | None = None
    confidence_level: str = "low"


class AnalysisUIResponse(BaseModel):
    """Análise completa no formato antigo; `viability_score` na escala 0..1000."""

    viability_score: int = Field(..., ge=0, le=1000)
    recommendation: str
    recommendation_rationale: str = ""
    recommended_provider: str = ""
    savings_summary: SavingsSummary
    flags: dict[str, list[Flag]]
    strategic_notes: list[str]
    action_plan: list[str]
