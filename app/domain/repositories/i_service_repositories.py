"""Contratos do catálogo curado de serviços: metadata e DE-PARA entre nuvens.

É dado de referência, igual para todos os usuários (não há `user_id`). O
DE-PARA diz qual serviço de cada nuvem equivale a qual; a metadata diz o grau
de acoplamento, a classe 6R e o esforço de migração de cada serviço.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from app.domain.analysis import ServiceComparison, ServiceMetadata


class IServiceMetadataRepository(ABC):
    """Leitura da metadata curada (`cloud_services_metadata`)."""

    @abstractmethod
    async def list_by_provider_and_category(
        self, provider: str, category: str | None = None
    ) -> list[ServiceMetadata]:
        """Metadata do provedor; `category` `None` traz todas."""
        ...

    @abstractmethod
    async def list_by_providers(
        self, providers: list[str]
    ) -> list[ServiceMetadata]:
        """Metadata dos provedores dados, em ordem por provedor e nome.

        A ordem é contrato: o resultado vira dicts por (provedor, serviço), e sem
        ordem fixa a linha que vence numa duplicata mudaria de uma execução para
        outra.
        """
        ...


class IServiceComparisonRepository(ABC):
    """Leitura do DE-PARA (`cloud_services_comparation`) e dos apelidos."""

    @abstractmethod
    async def find_equivalents(
        self, category: str, exclude_provider: str
    ) -> list[ServiceComparison]:
        """Serviços da mesma categoria em outros provedores."""
        ...

    @abstractmethod
    async def find_by_provider_and_service(
        self, provider: str, service_name: str
    ) -> ServiceComparison | None:
        """Linha do DE-PARA pelo nome exato, ou `None`."""
        ...

    @abstractmethod
    async def list_by_provider(
        self, provider: str
    ) -> list[ServiceComparison]:
        """Linhas do DE-PARA do provedor, por nome."""
        ...

    @abstractmethod
    async def list_all(self) -> list[ServiceComparison]:
        """O DE-PARA inteiro, por provedor e nome."""
        ...

    async def apelidos_aprovados(self, provider: str) -> dict[str, str]:
        """Nome da fatura (`service_key`) → linha do DE-PARA, aprovado pela curadoria
        (decisão 2.11). Sem curadoria, nenhum."""
        return {}
