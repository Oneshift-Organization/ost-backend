"""Porta para o modelo de linguagem que narra a análise.

O LLM recebe números já calculados e devolve texto e campos qualitativos; ele
nunca faz conta. Implementações em `infrastructure/llm/`; o orquestrador
escolhe o cliente e cuida do fallback.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pydantic import BaseModel


class ILLMClient(ABC):
    """Cliente de um provedor de LLM com saída estruturada."""

    @abstractmethod
    async def generate(self, prompt: str, response_model: type[BaseModel]) -> BaseModel:
        """Envia o prompt e devolve a resposta validada como `response_model`.

        Levanta `ValueError` quando a resposta não pode ser validada; erros do
        provedor sobem para o orquestrador decidir o fallback.
        """
        ...
