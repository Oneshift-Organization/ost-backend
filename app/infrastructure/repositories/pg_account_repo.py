"""Exclusão de conta no Postgres (implementa `IAccountRepository`).

Apaga só as tabelas-raiz com `user_id`; o resto cai pelas FKs `ON DELETE CASCADE`.
Roda na sessão da requisição, então a exclusão inteira é uma transação só.
"""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.repositories.i_account_repo import IAccountRepository
from app.infrastructure.database.models.analysis_job import AnalysisJobModel
from app.infrastructure.database.models.billing_reports import BillingReportModel
from app.infrastructure.database.models.inventory import InventoryModel
from app.infrastructure.database.models.terraform_generation_job import (
    TerraformGenerationJobModel,
)
from app.infrastructure.repositories.pg_institution_repo import PgInstitutionRepository

# Só as tabelas-raiz. Itens, enriquecimento e linhas não mapeadas caem com
# `billing_reports`; recursos e relações caem com `inventories` (FK ON DELETE
# CASCADE). Tabela nova com `user_id` e sem pai precisa entrar aqui.
_ROOT_MODELS = (
    TerraformGenerationJobModel,
    AnalysisJobModel,
    InventoryModel,
    BillingReportModel,
)


class PgAccountRepository(IAccountRepository):
    """Apaga todos os dados de um usuário."""
    def __init__(self, session: AsyncSession) -> None:
        self._s = session

    async def delete_user_data(self, user_id: UUID) -> None:
        """Desfaz primeiro os vínculos com instituições e depois apaga as tabelas-raiz.

        As instituições vêm antes: se o usuário é o último admin de alguma, a exclusão é
        recusada ali, antes de qualquer DELETE.
        """
        await PgInstitutionRepository(self._s).prepare_account_deletion(user_id)
        for model in _ROOT_MODELS:
            await self._s.execute(delete(model).where(model.user_id == user_id))
