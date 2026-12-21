"""Contrato da fila de curadoria de nomes de serviço (decisão 2.11)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol
from uuid import UUID


@dataclass(frozen=True, slots=True)
class ServicoNasFaturas:
    """Um nome de serviço por provedor e quantas faturas e clientes o trazem. Só contagens."""

    provider: str
    nome: str
    faturas: int
    clientes: int


class IServiceNameSuggestionRepository(Protocol):
    """Fila de sugestões de apelido para nomes de serviço vindos das faturas.

    Só a curadoria aprova; uma sugestão aprovada passa a casar o nome da fatura
    com a linha do DE-PARA (`IServiceComparisonRepository.apelidos_aprovados`).
    """

    async def servicos_das_faturas(self, usuarios_excluidos: list[UUID]) -> list[ServicoNasFaturas]:
        """Nomes de serviço por provedor, com quantas faturas e clientes os trazem.

        Fica de fora o que é teste: os `usuarios_excluidos` e arquivos de mock.
        """
        ...

    async def registrar(
        self,
        servico: ServicoNasFaturas,
        chave: str,
        alvo_sugerido: str | None,
        semelhanca: float | None,
    ) -> None:
        """Cria ou atualiza a entrada do nome na fila.

        As contagens sempre são atualizadas; a sugestão (`alvo_sugerido`,
        `semelhanca` de 0 a 1) só muda enquanto a entrada está pendente, para não
        desfazer uma decisão da curadoria.
        """
        ...
