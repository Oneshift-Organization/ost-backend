"""Lista os billings enviados pelo usuário (`GET /v1/billing-files`)."""

from dataclasses import dataclass
from uuid import UUID

from app.domain.entities.billing_report import BillingReport
from app.domain.repositories.i_billing_report_repo import IBillingReportRepository


@dataclass(frozen=True)
class ListBillingReportsInput:
    """O usuário e o máximo de billings a devolver."""

    user_id: UUID
    limit: int = 50


class ListBillingReportsUseCase:
    """Billings do usuário, até `limit`; a ordem vem do repositório."""

    def __init__(self, report_repo: IBillingReportRepository) -> None:
        self._repo = report_repo

    async def execute(self, payload: ListBillingReportsInput) -> list[BillingReport]:
        """Só os billings do próprio usuário."""
        return await self._repo.list_by_user(payload.user_id, limit=payload.limit)
