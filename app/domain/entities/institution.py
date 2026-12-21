"""Instituições: grupos de usuários que compartilham análises entre si.

Um membro publica uma análise dele na instituição; os outros membros a abrem
somente leitura, vendo apenas as visões (financeira, técnica, estratégica) que
um administrador liberou. O que vai na publicação é uma cópia congelada e
filtrada do resultado (`publication_snapshot`), nunca o billing bruto, o
inventário ou os payloads do agente.
"""

from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any
from uuid import UUID

from app.core.exceptions import ConflictError, ForbiddenError
from app.domain.entities.institution_dashboard import dashboard_snapshot


class InstitutionRole(StrEnum):
    """Papel do membro. `ADMIN` gerencia membros, convites e visões."""

    ADMIN = "admin"
    MEMBER = "member"


class InstitutionProfile(StrEnum):
    """Perfil único por membro, do modelo anterior às visões combináveis.

    Continua gravado para compatibilidade; hoje é derivado das visões
    (`profile_of_views`) e, quando o membro não tem visões, as define
    (`views_of_profile`).
    """

    ADMINISTRATIVE = "administrative"
    FINANCIAL = "financial"
    STRATEGIC = "strategic"
    ECONOMIST = "economist"
    TECHNICAL = "technical"


class InstitutionView(StrEnum):
    """O que um membro vê de uma análise compartilhada; combináveis entre si."""

    FINANCIAL = "financial"
    TECHNICAL = "technical"
    STRATEGIC = "strategic"


ALL_VIEWS = frozenset(InstitutionView)

# O perfil único de antes vira as visões que ele mostrava
_VIEWS_OF_PROFILE = {
    InstitutionProfile.ADMINISTRATIVE: ALL_VIEWS,
    InstitutionProfile.FINANCIAL: frozenset({InstitutionView.FINANCIAL}),
    InstitutionProfile.ECONOMIST: frozenset({InstitutionView.FINANCIAL}),
    InstitutionProfile.TECHNICAL: frozenset({InstitutionView.TECHNICAL}),
    InstitutionProfile.STRATEGIC: frozenset({InstitutionView.STRATEGIC}),
}


def views_of_profile(profile: InstitutionProfile) -> frozenset[InstitutionView]:
    """Visões equivalentes ao perfil antigo, para membros sem visões gravadas."""
    return _VIEWS_OF_PROFILE[profile]


def profile_of_views(views: frozenset[InstitutionView]) -> InstitutionProfile:
    """`profile` segue gravado para quem ainda o lê: uma visão é ela mesma; mais de uma, a geral."""
    if len(views) == 1:
        return InstitutionProfile(next(iter(views)).value)
    return InstitutionProfile.ADMINISTRATIVE


@dataclass(frozen=True)
class Membership:
    """Vínculo de um usuário com uma instituição.

    `can_publish` libera um membro comum a publicar análises; administrador
    sempre pode. `views` vazio cai no mapeamento do `profile`.
    """

    institution_id: UUID
    user_id: UUID
    display_name: str
    role: InstitutionRole
    profile: InstitutionProfile
    can_publish: bool
    joined_at: datetime
    views: frozenset[InstitutionView] = frozenset()

    def visible_views(self) -> frozenset[InstitutionView]:
        """Administrador vê a análise inteira; membro, as visões que um administrador marcou."""
        if self.role == InstitutionRole.ADMIN:
            return ALL_VIEWS
        return self.views or views_of_profile(self.profile)

    def require_admin(self) -> None:
        """Levanta `ForbiddenError` se o membro não é administrador."""
        if self.role != InstitutionRole.ADMIN:
            raise ForbiddenError("Somente administradores podem realizar esta ação.")

    def require_publisher(self) -> None:
        """Levanta `ForbiddenError` se o membro não pode publicar."""
        if self.role != InstitutionRole.ADMIN and not self.can_publish:
            raise ForbiddenError("Seu acesso permite apenas consultar as análises compartilhadas.")


def protect_last_admin(member: Membership, admin_count: int) -> None:
    """Impede que a instituição fique sem administrador.

    Levanta `ConflictError` quando `member` é o único administrador
    (`admin_count <= 1`) e está saindo ou sendo rebaixado/removido.
    """
    if member.role == InstitutionRole.ADMIN and admin_count <= 1:
        raise ConflictError(
            "Transfira a administração para outro membro ou exclua a instituição antes de sair."
        )


@dataclass(frozen=True)
class SharedAnalysisAccess:
    """A análise por trás de uma publicação, com o que quem a abre pode ver."""

    owner_id: UUID
    job_id: UUID
    views: frozenset[InstitutionView]

    def require(self, *any_of: InstitutionView) -> None:
        """Levanta `ForbiddenError` se nenhuma das visões pedidas foi liberada."""
        if self.views.isdisjoint(any_of):
            raise ForbiddenError("Esta parte da análise não faz parte da sua visão.")


@dataclass(frozen=True)
class PublicationSource:
    """Análise concluída que vai ser publicada: identificação e resultado da IA."""

    job_id: UUID
    report_id: UUID
    title: str
    provider: str
    analyzed_at: datetime
    result: dict[str, Any]


# Explicit allowlist: no raw billing, inventory, prompts or agent payloads.
SHARED_RESULT_FIELDS = (
    "viability_score",
    "oneshift_scores",
    "provider_comparison",
    "recommended_provider",
    "recommendation",
    "recommendation_rationale",
    "analysis_confidence",
    "savings_summary",
    "strategic_notes",
    "action_plan",
)


def publication_snapshot(source: PublicationSource) -> dict[str, Any]:
    """Cópia congelada e filtrada do resultado, gravada na publicação.

    Só passam os campos de `SHARED_RESULT_FIELDS`, um resumo do
    `decision_support` (sem evidências) e a projeção do dashboard. Usa
    `deepcopy` para que mudanças posteriores na análise de origem não alterem o
    que já foi compartilhado. `analyzed_at` sem fuso é tratado como UTC.
    """
    decision = source.result.get("decision_support")
    summary = None
    if isinstance(decision, dict):
        summary = {
            key: deepcopy(decision.get(key))
            for key in (
                "policy_version",
                "outcome",
                "selected_provider",
                "selection_reason",
                "comparison_basis",
                "limitations",
                "confidence",
            )
        }
        score = decision.get("score")
        if isinstance(score, dict):
            summary["score"] = {
                key: deepcopy(score.get(key))
                for key in (
                    "value",
                    "status",
                    "assessment_method",
                    "missing_information",
                )
            }
            summary["axes"] = [
                {key: axis.get(key) for key in ("id", "label", "value", "weight")}
                for axis in score.get("axes", [])
                if isinstance(axis, dict)
            ]
    return {
        "version": "institution-dashboard-v2",
        "dashboard": dashboard_snapshot(source.result),
        "provider": source.provider,
        "analyzed_at": source.analyzed_at.replace(tzinfo=UTC).isoformat()
        if source.analyzed_at.tzinfo is None
        else source.analyzed_at.isoformat(),
        "decision": summary,
        "result": {
            key: deepcopy(source.result[key])
            for key in SHARED_RESULT_FIELDS
            if key in source.result
        },
    }
