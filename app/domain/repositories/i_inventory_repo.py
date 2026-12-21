"""Contrato do repositório de inventário (I5).

Toda consulta filtra por ``user_id``: inventário de outro usuário é tratado como
inexistente (a rota responde 404 e não revela que existe).
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Protocol
from uuid import UUID

from app.domain.entities.inventario_enviado import InventarioEnviado
from app.domain.entities.topologia import Inventario, Recurso, TipoDeRecurso


class IInventoryRepository(Protocol):
    """Persistência dos envios de inventário e do conteúdo normalizado deles."""

    async def salvar(self, inventario: InventarioEnviado) -> None:
        """Insere o envio novo."""
        ...

    async def atualizar(self, inventario: InventarioEnviado) -> None:
        """Grava o estado atual do envio (status, contagens, declarações)."""
        ...

    async def obter(self, inventario_id: UUID, user_id: UUID) -> InventarioEnviado | None:
        """Envio do usuário, ou `None`."""
        ...

    async def listar(
        self, user_id: UUID, *, limite: int = 50, deslocamento: int = 0
    ) -> list[InventarioEnviado]:
        """Envios do usuário, do mais recente ao mais antigo, paginados."""
        ...

    async def apagar(self, inventario_id: UUID, user_id: UUID) -> bool:
        """Apaga o envio e, em cascata, o conteúdo; `False` se não era do usuário."""
        ...

    async def gravar_conteudo(
        self, inventario_id: UUID, user_id: UUID, conteudo: Inventario
    ) -> None:
        """Substitui recursos, relações e regras (idempotente: apaga e insere)."""
        ...

    async def carregar_conteudo(self, inventario: InventarioEnviado) -> Inventario:
        """Remonta o `Inventario` gravado, em ordem determinística por chave."""
        ...

    async def listar_recursos(
        self,
        inventario_id: UUID,
        user_id: UUID,
        *,
        tipo: TipoDeRecurso | None = None,
        limite: int = 100,
        deslocamento: int = 0,
    ) -> tuple[list[Recurso], int]:
        """Página de recursos ordenada pela chave, e o total."""
        ...

    async def contar_por_tipo(self, inventario_id: UUID, user_id: UUID) -> dict[str, int]:
        """Quantidade de recursos por tipo canônico."""
        ...

    async def chaves_existentes(
        self, inventario_id: UUID, user_id: UUID, chaves: Iterable[str]
    ) -> set[str]:
        """Quais das chaves dadas existem no inventário do usuário."""
        ...
