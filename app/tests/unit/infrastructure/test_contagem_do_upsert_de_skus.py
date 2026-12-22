"""`bulk_upsert` separa inseridos de atualizados pelo `RETURNING (xmax = 0)`.

Antes o contador de atualizados era sempre 0: o upsert do Postgres devolve rowcount 1
nos dois casos.
"""

from __future__ import annotations

from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.domain.entities.cloud_sku import CloudSku
from app.infrastructure.repositories.pg_cloud_sku_repo import PgCloudSkuRepository


def _sku(sku_id: str) -> CloudSku:
    return CloudSku(
        sku_id=sku_id,
        provider="AWS",
        service_name="AmazonEC2",
        currency="USD",
        service_type="compute",
        category="compute",
        region="us-east-1",
        usage_unit="Hrs",
        price_per_unit=Decimal("0.1"),
    )


@pytest.mark.asyncio
async def test_conta_inseridos_e_atualizados_separadamente() -> None:
    resultados = []
    for inserido in (True, False, False):
        r = MagicMock()
        r.scalar_one.return_value = inserido
        resultados.append(r)
    session = MagicMock()
    session.execute = AsyncMock(side_effect=resultados)
    session.commit = AsyncMock()

    contagem = await PgCloudSkuRepository(session).bulk_upsert(
        [_sku("a"), _sku("b"), _sku("c")]
    )

    assert contagem == (1, 2)
    sql = str(session.execute.call_args_list[0].args[0])
    assert "xmax = 0" in sql
