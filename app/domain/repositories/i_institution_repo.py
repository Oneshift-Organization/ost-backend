"""Contrato do repositório de instituições, membros, convites e publicações.

`actor` é sempre o usuário autenticado. Toda operação numa instituição exige
que ele seja membro; instituição da qual ele não participa responde
`NotFoundError`, sem revelar que existe. Ações de administrador levantam
`ForbiddenError` para membro comum. Os retornos `dict` já vêm no formato
das respostas da API.
"""

from __future__ import annotations

from typing import Any, Protocol
from uuid import UUID

from app.domain.entities.institution import (
    InstitutionRole,
    InstitutionView,
    SharedAnalysisAccess,
)


class IInstitutionRepository(Protocol):
    """Persistência e regras de acesso das instituições."""

    async def create(self, actor: UUID, name: str, display_name: str) -> dict[str, Any]:
        """Cria a instituição com o `actor` como administrador, com todas as visões."""
        ...

    async def join(self, actor: UUID, code: str, display_name: str) -> dict[str, Any]:
        """Entra pela senha do convite, como membro com a visão estratégica.

        Convite vale uma vez e expira; inválido, expirado ou usado levanta
        `NotFoundError`, e quem já é membro recebe `ConflictError`.
        """
        ...

    async def list_for_user(self, actor: UUID, limit: int, offset: int) -> list[dict[str, Any]]:
        """Instituições de que o `actor` participa, com o vínculo dele."""
        ...

    async def detail(self, actor: UUID, institution_id: UUID) -> dict[str, Any]:
        """Instituição e o vínculo do `actor` com ela."""
        ...

    async def rename(self, actor: UUID, institution_id: UUID, name: str) -> None:
        """Troca o nome. Só administrador."""
        ...

    async def remove(self, actor: UUID, institution_id: UUID) -> None:
        """Exclui a instituição. Só administrador."""
        ...

    async def members(
        self, actor: UUID, institution_id: UUID, limit: int, offset: int
    ) -> list[dict[str, Any]]:
        """Página dos membros, por ordem de entrada."""
        ...

    async def update_member(
        self,
        actor: UUID,
        institution_id: UUID,
        target: UUID,
        *,
        role: InstitutionRole,
        views: frozenset[InstitutionView],
        can_publish: bool,
    ) -> None:
        """Troca papel, visões e permissão de publicar de um membro. Só administrador.

        Rebaixar quem é administrador revoga os convites que ele criou e não pode
        deixar a instituição sem administrador (`ConflictError`).
        """
        ...

    async def remove_member(self, actor: UUID, institution_id: UUID, target: UUID) -> None:
        """Remove um membro (administrador) ou o próprio `actor` (sair).

        Revoga os convites do removido e protege o último administrador.
        """
        ...

    async def create_invite(self, actor: UUID, institution_id: UUID) -> dict[str, Any]:
        """Gera um convite de uso único que expira em uma hora. Só administrador.

        A senha só aparece nesta resposta; o banco guarda apenas o hash dela.
        """
        ...

    async def invites(
        self, actor: UUID, institution_id: UUID, limit: int, offset: int
    ) -> list[dict[str, Any]]:
        """Página dos convites, do mais recente ao mais antigo. Só administrador."""
        ...

    async def revoke_invite(self, actor: UUID, institution_id: UUID, invite_id: UUID) -> None:
        """Revoga um convite. Só administrador."""
        ...

    async def publish(self, actor: UUID, institution_id: UUID, job_id: UUID) -> dict[str, Any]:
        """Publica uma análise concluída e ativa do `actor` na instituição.

        Exige permissão de publicar. Grava uma cópia filtrada (`publication_snapshot`)
        e é idempotente: publicar a mesma análise de novo devolve a publicação
        existente.
        """
        ...

    async def publications(
        self, actor: UUID, institution_id: UUID, limit: int, offset: int
    ) -> list[dict[str, Any]]:
        """Página das publicações, da mais recente à mais antiga."""
        ...

    async def publication(
        self, actor: UUID, institution_id: UUID, publication_id: UUID
    ) -> dict[str, Any]:
        """Uma publicação da instituição, ou `NotFoundError`."""
        ...

    async def shared_analysis(
        self,
        actor: UUID,
        institution_id: UUID,
        publication_id: UUID,
        requested: frozenset[InstitutionView] | None = None,
    ) -> SharedAnalysisAccess:
        """Acesso à análise publicada, recortado pelas visões de quem abre.

        `requested` só restringe (o "ver como"), nunca amplia; o autor vê a sua
        inteira.
        """
        ...

    async def unpublish(self, actor: UUID, institution_id: UUID, publication_id: UUID) -> None:
        """Retira a publicação. O autor pode; outro membro, só se for administrador."""
        ...
