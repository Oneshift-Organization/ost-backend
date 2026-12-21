"""Configuração do log estruturado (structlog) da aplicação.

Todo log sai em JSON numa linha, com nível e timestamp ISO em UTC, para ser
lido pelo agregador do cluster sem parsing de texto. O nível vem de
`LOG_LEVEL` (ver `core/config.py`).
"""

import logging
import sys

import structlog

from app.core.config import get_settings


def configure_logging() -> None:
    """Liga o structlog com saída JSON no stdout.

    Chamado uma vez no `lifespan` da aplicação. `merge_contextvars` faz os
    campos ligados via `structlog.contextvars` entrarem em todas as linhas.
    """
    settings = get_settings()
    level = getattr(logging, settings.log_level, logging.INFO)

    logging.basicConfig(
        format="%(message)s",
        stream=sys.stdout,
        level=level,
    )

    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso", utc=True),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(level),
        context_class=dict,
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=True,
    )


def get_logger(name: str | None = None) -> structlog.stdlib.BoundLogger:
    """Logger estruturado; use `name=__name__` para saber de onde veio a linha."""
    return structlog.get_logger(name)
