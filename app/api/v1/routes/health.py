"""`GET /v1/health`: sonda de vida para o orquestrador, sem autenticação.

Responde 200 mesmo com o banco fora (`status=degraded`), para a sonda de
liveness não reiniciar o pod por causa de uma queda do Postgres compartilhado.
"""

from fastapi import APIRouter, status
from sqlalchemy import text

from app.api.deps import DbSession

router = APIRouter()


@router.get("/health", status_code=status.HTTP_200_OK)
async def health(session: DbSession) -> dict[str, str]:
    """Liveness + DB connectivity probe."""
    try:
        await session.execute(text("SELECT 1"))
        return {"status": "ok", "db": "ok"}
    except Exception:
        return {"status": "degraded", "db": "down"}
