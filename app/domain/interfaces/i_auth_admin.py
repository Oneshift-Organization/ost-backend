"""Porta para a administração de usuários no provedor de identidade (Supabase Auth)."""

from __future__ import annotations

from abc import ABC, abstractmethod
from uuid import UUID


class IAuthAdmin(ABC):
    """Operações administrativas sobre contas no provedor de identidade.

    O backend só valida tokens; criar e apagar o login fica no provedor. Usado na
    exclusão de conta, depois de apagar os dados do usuário no banco.
    """

    @abstractmethod
    async def delete_user(self, user_id: UUID) -> None:
        """Remove o usuário do provedor de identidade. Idempotente."""
        ...
