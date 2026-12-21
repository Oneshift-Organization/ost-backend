"""Contratos dos repositórios do snapshot do agente.

Toda consulta filtra por ``user_id``: snapshot ou envio de outro usuário é
tratado como inexistente.
"""

from __future__ import annotations

from datetime import datetime
from typing import Protocol
from uuid import UUID

from app.domain.entities.agent_snapshot import AgentSnapshot, AgentSubmission


class IAgentSnapshotRepository(Protocol):
    """Persistência dos snapshots congelados que o agente lê."""

    async def gravar_ou_reaproveitar(self, snapshot: AgentSnapshot) -> tuple[AgentSnapshot, bool]:
        """Grava, ou devolve o existente com o mesmo conteúdo com a validade
        renovada. O segundo valor diz se foi reaproveitado. Garantido no banco:
        duas preparações simultâneas iguais dão um snapshot só."""
        ...

    async def obter(self, snapshot_id: UUID, user_id: UUID) -> AgentSnapshot | None:
        """Snapshot do usuário, ou `None` (inclusive se for de outro usuário)."""
        ...

    async def travar(self, snapshot_id: UUID, user_id: UUID) -> AgentSnapshot | None:
        """Lê com lock de linha até o fim da transação (`SELECT … FOR UPDATE`)."""
        ...

    async def expurgar(self, vencidos_antes_de: datetime) -> int:
        """Apaga os vencidos antes do instante **que não têm envio**."""
        ...


class IAgentSubmissionRepository(Protocol):
    """Persistência dos envios do agente, com revisões por snapshot."""

    async def por_conteudo(self, snapshot_id: UUID, request_hash: str) -> AgentSubmission | None:
        """Envio já gravado com o mesmo corpo no snapshot, ou `None`."""
        ...

    async def proxima_revisao(self, snapshot_id: UUID) -> int:
        """Número da próxima revisão do snapshot (1 no primeiro envio)."""
        ...

    async def gravar(self, envio: AgentSubmission) -> None:
        """Grava o envio; unicidade por (snapshot, request_hash) e (snapshot, revisão)."""
        ...

    async def obter(self, submission_id: UUID, user_id: UUID) -> AgentSubmission | None:
        """Envio do usuário, ou `None` (inclusive se for de outro usuário)."""
        ...

    async def listar(
        self,
        user_id: UUID,
        *,
        report_id: UUID | None = None,
        snapshot_id: UUID | None = None,
        limite: int = 20,
    ) -> list[AgentSubmission]:
        """Do mais recente para o mais antigo."""
        ...
