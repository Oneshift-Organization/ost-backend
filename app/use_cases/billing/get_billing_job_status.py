"""Status de um job de ingestão de billing (`GET /v1/billing-files/{job_id}`).

O front faz polling nesta rota enquanto a BackgroundTask processa o arquivo.
O status percorre QUEUED -> PROCESSING -> DONE | FAILED.
"""

from dataclasses import dataclass
from uuid import UUID

from app.core.exceptions import NotFoundError
from app.domain.entities.billing_report import BillingReport
from app.domain.repositories.i_billing_report_repo import IBillingReportRepository


@dataclass(frozen=True)
class GetBillingJobStatusInput:
    """O job consultado e o usuário que consulta."""

    user_id: UUID
    report_id: UUID


class GetBillingJobStatusUseCase:
    """Lê o `BillingReport` do usuário.

    A busca já filtra por `user_id`: billing de outro usuário dá o mesmo
    `NotFoundError` (404) de billing inexistente, para não revelar que existe.
    """

    def __init__(self, report_repo: IBillingReportRepository) -> None:
        self._repo = report_repo

    async def execute(self, payload: GetBillingJobStatusInput) -> BillingReport:
        """O report com status, contagem de linhas e erro, se houver."""
        report = await self._repo.get_by_id(payload.report_id, payload.user_id)
        if report is None:
            raise NotFoundError(f"billing job {payload.report_id} not found")
        return report
