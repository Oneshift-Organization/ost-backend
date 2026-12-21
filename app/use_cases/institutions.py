"""Instituições: criar, entrar por código de convite e publicar uma análise.

Os três use cases só repassam ao `IInstitutionRepository`. As regras de
permissão (papel, visões liberadas, quem pode publicar) ficam no repositório,
que levanta erro quando o usuário não pode executar a ação.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from uuid import UUID

from app.domain.repositories.i_institution_repo import IInstitutionRepository


@dataclass(frozen=True)
class CreateInstitutionInput:
    """Nome da instituição e o nome de exibição do criador nela."""

    user_id: UUID
    name: str
    display_name: str


@dataclass(frozen=True)
class JoinInstitutionInput:
    """Código do convite e o nome de exibição do usuário na instituição."""

    user_id: UUID
    code: str
    display_name: str


@dataclass(frozen=True)
class PublishAnalysisInput:
    """A análise (`job_id`) a publicar e a instituição de destino."""

    user_id: UUID
    institution_id: UUID
    job_id: UUID


class CreateInstitutionUseCase:
    """Cria a instituição; o criador entra como admin, com todas as visões e publicação."""

    def __init__(self, repository: IInstitutionRepository) -> None:
        self._repo = repository

    async def execute(self, data: CreateInstitutionInput) -> dict[str, Any]:
        """A instituição criada, com a participação do criador."""
        return await self._repo.create(data.user_id, data.name, data.display_name)


class JoinInstitutionUseCase:
    """Entra numa instituição pelo código do convite."""

    def __init__(self, repository: IInstitutionRepository) -> None:
        self._repo = repository

    async def execute(self, data: JoinInstitutionInput) -> dict[str, Any]:
        """A instituição em que o usuário entrou."""
        return await self._repo.join(data.user_id, data.code, data.display_name)


class PublishAnalysisUseCase:
    """Publica na instituição uma cópia (snapshot) da análise `job_id` do usuário."""

    def __init__(self, repository: IInstitutionRepository) -> None:
        self._repo = repository

    async def execute(self, data: PublishAnalysisInput) -> dict[str, Any]:
        """A publicação criada."""
        return await self._repo.publish(data.user_id, data.institution_id, data.job_id)
