"""Contrato de persistência dos jobs de análise de migração."""

from __future__ import annotations

from abc import ABC, abstractmethod
from uuid import UUID

from app.domain.entities.analysis_job import AnalysisJob


class IAnalysisJobRepository(ABC):
    """Grava e lê jobs de análise.

    As leituras filtram por `user_id`: job de outro usuário volta como `None`,
    e a rota responde 404 sem revelar que ele existe.
    """

    @abstractmethod
    async def create(self, job: AnalysisJob) -> None:
        """Insere o job. Um segundo job ativo no mesmo relatório viola o índice único."""
        ...

    @abstractmethod
    async def update(self, job: AnalysisJob) -> None:
        """Grava o estado atual do job (status, resultado, erro, datas)."""
        ...

    @abstractmethod
    async def get_by_id(self, job_id: UUID, user_id: UUID) -> AnalysisJob | None:
        """Job do usuário, ou `None`."""
        ...

    @abstractmethod
    async def get_by_external_id(self, external_id: UUID, user_id: UUID) -> AnalysisJob | None:
        """Job do usuário pela chave de idempotência do cliente, ou `None`."""
        ...
