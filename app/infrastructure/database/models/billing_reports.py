"""Model da tabela `billing_reports`: um upload de arquivo de billing.

Também é o estado do job de ingestão (`queued -> processing -> done | failed`).
Apagar o relatório apaga, em cascata, itens, enriquecidos, linhas sem mapeamento e
snapshots do agente.
"""

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import DateTime, Index, String, func
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.infrastructure.database.base import Base


class BillingReportModel(Base):
    """Um arquivo enviado pelo usuário e o estado do processamento dele.

    `provider` e `schema_version` ficam nulos até o detector reconhecer o formato.
    `external_id` é a chave de idempotência opcional do cliente; `alias` é o nome que o
    usuário dá ao relatório na tela.
    """
    __tablename__ = "billing_reports"

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)

    provider: Mapped[str | None] = mapped_column(String(10), nullable=True)
    schema_version: Mapped[str | None] = mapped_column(String(50), nullable=True)
    source_filename: Mapped[str | None] = mapped_column(String(500), nullable=True)
    alias: Mapped[str | None] = mapped_column(String(120), nullable=True)

    status: Mapped[str] = mapped_column(String(20), nullable=False, default="queued")
    row_count: Mapped[int] = mapped_column(default=0, nullable=False)
    error_message: Mapped[str | None] = mapped_column(String(2000), nullable=True)

    external_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), nullable=True, index=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    __table_args__ = (Index("ix_billing_reports_user_id_created_at", "user_id", "created_at"),)
