"""Nome que o usuário dá ao billing (M9). A tela mostra o alias no lugar do arquivo."""

from dataclasses import dataclass
from uuid import UUID

from app.core.exceptions import NotFoundError
from app.domain.entities.billing_report import BillingReport
from app.domain.repositories.i_billing_report_repo import IBillingReportRepository


@dataclass(frozen=True)
class RenameBillingReportInput:
    """O billing a renomear e o alias novo."""

    user_id: UUID
    report_id: UUID
    # None ou vazio tira o alias
    alias: str | None


class RenameBillingReportUseCase:
    """Troca o alias de um billing do usuário.

    A validação do nome (tamanho, caractere de controle) fica na entidade, em
    `BillingReport.renomear`; nome inválido levanta `ValidationError`. Billing
    de outro usuário dá 404.
    """

    def __init__(self, report_repo: IBillingReportRepository) -> None:
        self._repo = report_repo

    async def execute(self, payload: RenameBillingReportInput) -> BillingReport:
        """O report com o alias já normalizado (espaços colapsados, vazio vira None)."""
        report = await self._repo.get_by_id(payload.report_id, payload.user_id)
        if report is None:
            raise NotFoundError(f"billing job {payload.report_id} not found")
        report.renomear(payload.alias)
        await self._repo.rename(report.id, payload.user_id, report.alias)
        return report
