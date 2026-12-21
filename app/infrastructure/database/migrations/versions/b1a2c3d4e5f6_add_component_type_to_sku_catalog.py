"""add_component_type_to_sku_catalog

Revision ID: b1a2c3d4e5f6
Revises: a1f6761f2452
Create Date: 2026-05-30 18:30:00.000000
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = 'b1a2c3d4e5f6'
down_revision: str | None = 'a1f6761f2452'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        'cloud_sku_catalog',
        sa.Column(
            'component_type',
            sa.String(length=30),
            nullable=False,
            server_default='unclassified',
        ),
    )


def downgrade() -> None:
    op.drop_column('cloud_sku_catalog', 'component_type')
