"""`seed_catalog_pareto.main()` pode rodar duas vezes no mesmo processo.

Antes, `entry.pop("price")` tirava o preço de `CATALOG_SEED` e a segunda execução
dava KeyError.
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest

from app.infrastructure.database import seed_catalog_pareto as seed


@pytest.mark.asyncio
async def test_main_duas_vezes_nao_altera_a_constante(monkeypatch) -> None:
    resultado = MagicMock(rowcount=1)
    session = MagicMock()
    session.execute = AsyncMock(return_value=resultado)
    session.commit = AsyncMock()
    contexto = MagicMock()
    contexto.__aenter__ = AsyncMock(return_value=session)
    contexto.__aexit__ = AsyncMock(return_value=False)
    monkeypatch.setattr(seed, "get_sessionmaker", lambda: lambda: contexto)

    await seed.main()
    await seed.main()

    assert all("price" in entry for entry in seed.CATALOG_SEED)
    assert session.execute.await_count == 2 * len(seed.CATALOG_SEED)
