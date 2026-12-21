"""Parsers de fatura, um por formato de export (CUR, Cost Explorer, invoice
da AWS, cost details da Azure, BigQuery e Cost Table do GCP, Cost Report da OCI).

A ordem de tentativa não fica aqui: é a lista ``detector.PARSERS``.
"""

from app.infrastructure.file_ingestion.parsers.aws_cost_explorer_parser import (
    AWSCostExplorerParser,
)
from app.infrastructure.file_ingestion.parsers.aws_invoice_parser import (
    AwsDetailedBillingParser,
)
from app.infrastructure.file_ingestion.parsers.aws_parser import AWSParser
from app.infrastructure.file_ingestion.parsers.azure_parser import AzureParser
from app.infrastructure.file_ingestion.parsers.gcp_cost_table_parser import (
    GcpCostTableParser,
)
from app.infrastructure.file_ingestion.parsers.gcp_parser import GCPParser
from app.infrastructure.file_ingestion.parsers.oci_parser import OCIParser

__all__ = [
    "AWSCostExplorerParser",
    "AWSParser",
    "AwsDetailedBillingParser",
    "AzureParser",
    "GCPParser",
    "GcpCostTableParser",
    "OCIParser",
]
