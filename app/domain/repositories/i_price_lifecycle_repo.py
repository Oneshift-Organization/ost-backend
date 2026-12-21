"""Contrato do repositório do ciclo de vida do preço.

A regra (score, estados VIVO → ADUBO) é pura e mora em
`domain/services/ciclo_de_vida_do_preco.py`; este contrato só lê o que ela
precisa (regras, pesos das fontes, pontos e observações) e grava o resultado.
O estado só rotula o preço: nunca altera o número cotado.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from app.domain.services.ciclo_de_vida_do_preco import (
    Avaliacao,
    Observacao,
    PesoDaFonte,
    RegraDoCiclo,
)

# (provedor, sku, região): a chave de um ponto de preço
ChaveDoPreco = tuple[str, str, str]


@dataclass(frozen=True, slots=True)
class PontoDoCiclo:
    """Um ponto de preço como o ciclo o enxerga: identidade, valor e data da coleta."""

    chave: ChaveDoPreco
    service_type: str
    service_name: str
    preco: Decimal
    moeda: str
    unidade: str
    confianca: str
    capturado_em: datetime


@dataclass(frozen=True, slots=True)
class NovaObservacao:
    """Uma observação a gravar sobre um ponto de preço (sync, billing ou agente)."""

    chave: ChaveDoPreco
    observacao: Observacao
    moeda: str
    unidade: str
    # O ponto já tinha outro valor: a versão dele sobe
    troca: bool = False


class IPriceLifecycleRepository(ABC):
    """Leitura e escrita do estado do ciclo de vida dos preços."""

    @abstractmethod
    async def regras(self) -> list[tuple[str, str | None, RegraDoCiclo]]:
        """Regras ativas do ciclo: (padrão do tipo, padrão do nome, regra)."""

    @abstractmethod
    async def pesos(self) -> dict[str, PesoDaFonte]:
        """Peso de cada fonte e se ela confirma."""

    @abstractmethod
    async def pontos(self) -> list[PontoDoCiclo]:
        """Todos os pontos de preço."""

    @abstractmethod
    async def observacoes(self) -> dict[ChaveDoPreco, list[Observacao]]:
        """As observações gravadas, por ponto."""

    @abstractmethod
    async def registrar(self, novas: Sequence[NovaObservacao]) -> int:
        """Grava observações; troca de valor sobe a versão do ponto."""

    @abstractmethod
    async def atualizar(self, avaliacoes: Sequence[tuple[ChaveDoPreco, Avaliacao]]) -> int:
        """Grava estado, score, confirmação e fonte em cada ponto."""
