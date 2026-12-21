"""Contrato da exclusão de conta: remoção de todos os dados do usuário."""

from __future__ import annotations

from abc import ABC, abstractmethod
from uuid import UUID


class IAccountRepository(ABC):
    """Operações sobre a conta inteira do usuário, não sobre um recurso."""

    @abstractmethod
    async def delete_user_data(self, user_id: UUID) -> None:
        """Apaga tudo que pertence ao usuário, em todas as tabelas."""
        ...
