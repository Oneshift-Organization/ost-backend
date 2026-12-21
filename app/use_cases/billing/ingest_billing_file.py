"""Ingestão pesada de um billing já registrado em QUEUED.

Roda numa BackgroundTask do FastAPI (sem Celery no MVP): a rota devolve 202 com
o `job_id` e o front acompanha pelo status.

Passos, em ordem:

1. Marca o `BillingReport` como PROCESSING.
2. `detect_and_parse` escolhe o parser pelo conteúdo do arquivo (não pelo nome)
   e devolve o DataFrame normalizado.
3. `deduplicate` remove linhas repetidas pelo `line_hash`.
4. `validate_normalized_df` confere o schema (Pandera).
5. Apaga as linhas antigas do report e insere as novas: reprocessar o mesmo
   arquivo não duplica custo.
6. `BuildBillingEnrichedUseCase` cruza as linhas com o catálogo de SKUs e grava
   `billing_enriched` e as linhas sem mapeamento.
7. Marca DONE com contagem de linhas, provedor e versão do schema do parser.

Repositórios: `IBillingReportRepository` e `IBillingItemRepository`.

Em falha a exceção sobe sem tocar no banco (ver o comentário no `except`). Quem
chama (`_run_ingest_isolated`, na rota de billing) desfaz a sessão e grava
FAILED numa sessão nova.
"""

from dataclasses import dataclass
from pathlib import Path
from uuid import UUID

from app.core.exceptions import IngestionError
from app.core.logging import get_logger
from app.domain.repositories.i_billing_item_repo import IBillingItemRepository
from app.domain.repositories.i_billing_report_repo import IBillingReportRepository
from app.domain.value_objects.cloud_provider import CloudProvider
from app.infrastructure.file_ingestion.detector import detect_and_parse
from app.infrastructure.file_ingestion.normalizer import (
    dataframe_to_items,
    deduplicate,
)
from app.infrastructure.file_ingestion.validator import validate_normalized_df
from app.use_cases.analysis.build_billing_enriched import (
    BuildBillingEnrichedInput,
    BuildBillingEnrichedUseCase,
)

_log = get_logger(__name__)


@dataclass(frozen=True)
class IngestBillingFileInput:
    """O report já criado em QUEUED e o arquivo temporário a processar."""

    user_id: UUID
    report_id: UUID
    file_path: Path


class IngestBillingFileUseCase:
    """Processa o arquivo do billing e deixa o report em DONE ou propaga o erro."""

    def __init__(
        self,
        report_repo: IBillingReportRepository,
        item_repo: IBillingItemRepository,
        enriched_uc: "BuildBillingEnrichedUseCase",
    ) -> None:
        self._reports = report_repo
        self._items = item_repo
        self._enriched_uc = enriched_uc

    async def execute(self, payload: IngestBillingFileInput) -> None:
        """Roda os passos do módulo; `IngestionError` se o report não existe para o usuário."""
        report = await self._reports.get_by_id(payload.report_id, payload.user_id)
        if report is None:
            raise IngestionError(f"report {payload.report_id} not found for user")

        report.mark_processing()
        await self._reports.update(report)

        try:
            parser, df = detect_and_parse(payload.file_path, payload.user_id, payload.report_id)
            df = deduplicate(df)
            validate_normalized_df(df)

            items = dataframe_to_items(df, report.id)

            await self._items.delete_by_report(report.id, payload.user_id)
            inserted = await self._items.bulk_insert(items)

            await self._enriched_uc.execute(
                BuildBillingEnrichedInput(user_id=payload.user_id, report_id=report.id)
            )

            report.mark_done(
                row_count=inserted,
                provider=CloudProvider(df.iloc[0]["provider"]),
                schema_version=parser.get_schema_version(),
            )
            await self._reports.update(report)
            _log.info(
                "billing_ingest_done",
                report_id=str(report.id),
                rows=inserted,
                provider=report.provider.value if report.provider else None,
            )
        except Exception:
            _log.exception("billing_ingest_failed", report_id=str(report.id))
            # Do NOT touch the DB here — the transaction is aborted from the
            # inner error; writing would raise InFailedSQLTransactionError and
            # hide the root cause. The caller (_run_ingest_isolated) persists
            # the failure in a fresh session via _persist_failure.
            raise
