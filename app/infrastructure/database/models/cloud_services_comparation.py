"""Model da tabela `cloud_services_comparation`: o DE-PARA de serviços entre nuvens.

Cada linha diz que o serviço `service_name` do `provider` faz o papel
(`category`, `service_type`); serviços de nuvens diferentes com o mesmo
`service_type` são equivalentes. A carga autoritativa vem de
`cloud_services_mapping.csv` pelo `seed_from_csv`.
"""

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import DateTime, Index, String, func
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.infrastructure.database.base import Base


class CloudServiceComparisonModel(Base):
    """Um serviço de uma nuvem e o papel que ele ocupa no DE-PARA.

    `doc_origin` guarda as fontes públicas usadas para afirmar a equivalência.
    """
    __tablename__ = "cloud_services_comparation"

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    category: Mapped[str] = mapped_column(String(50), nullable=False)
    service_type: Mapped[str] = mapped_column(String(100), nullable=False)
    provider: Mapped[str] = mapped_column(String(10), nullable=False)
    service_name: Mapped[str] = mapped_column(String(200), nullable=False)
    doc_origin: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    __table_args__ = (
        Index("ix_cloud_services_comparation_category_type", "category", "service_type"),
    )
