"""Claims do usuário autenticado, extraídas do JWT do Supabase."""

from pydantic import BaseModel, ConfigDict


class UserClaims(BaseModel):
    """Quem chama a API. `sub` é o UUID do usuário e a chave de isolamento dos dados."""

    model_config = ConfigDict(frozen=True)

    sub: str
    email: str | None = None
    role: str = "authenticated"
