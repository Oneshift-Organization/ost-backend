"""Provedores de nuvem suportados.

Os valores são minúsculos; o catálogo de SKUs grava em maiúsculas, por isso as
buscas nele não diferenciam maiúsculas.
"""

from enum import StrEnum


class CloudProvider(StrEnum):
    """Identificador de provedor usado no billing, nas análises e nas rotas."""

    AWS = "aws"
    AZURE = "azure"
    GCP = "gcp"
    OCI = "oci"
