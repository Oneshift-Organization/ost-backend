"""Contrato dos normalizadores de inventário.

Um normalizador por formato. Cada envio cria instâncias novas: o normalizador
acumula os arquivos do seu formato (``consumir``) e só no fim resolve as
referências entre eles (``finalizar``), porque a VM pode citar uma subrede que
está noutro arquivo.

A coleta ativa (I10) vai produzir os mesmos documentos que o cliente exporta
hoje e reusar estes normalizadores sem mudança.
"""

from __future__ import annotations

from typing import Any, ClassVar, Protocol

from app.domain.entities.topologia import Inventario
from app.infrastructure.inventory_ingestion.leitura import ArquivoLido


class Normalizador(Protocol):
    """Interface de um normalizador de inventário. ``formato`` é o nome gravado
    no diagnóstico do envio e a chave que agrupa os arquivos do mesmo formato."""

    formato: ClassVar[str]

    @classmethod
    def reconhece(cls, objeto: dict[str, Any] | None, primeiro: dict[str, Any] | None) -> bool:
        """``objeto`` quando o arquivo é um objeto JSON; ``primeiro`` quando é
        uma sequência (o primeiro item). Olha o conteúdo, nunca o nome."""
        ...

    def consumir(self, arquivo: ArquivoLido) -> None:
        """Acumula os recursos de mais um arquivo do formato; não resolve nada ainda."""
        ...

    def finalizar(self) -> Inventario:
        """Resolve as referências entre os arquivos e devolve o inventário do formato."""
        ...
