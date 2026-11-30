"""add session-bound csrf digest and expiry to auth_sessions

Revision ID: d4e5f6a7b8c9
Revises: c3d4e5f6a7b8
Create Date: 2026-11-08 18:00:00.000000

Adds csrf_digest and csrf_expires_at columns to auth_sessions table
to cryptographically bind CSRF tokens to active persistent refresh sessions.
"""
from alembic import op
import sqlalchemy as sa

revision = "d4e5f6a7b8c9"
down_revision = "c3d4e5f6a7b8"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("auth_sessions") as batch_op:
        batch_op.add_column(sa.Column("csrf_digest", sa.String(64), nullable=True))
        batch_op.add_column(sa.Column("csrf_expires_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.create_index("ix_auth_sessions_csrf_digest", ["csrf_digest"])


def downgrade():
    with op.batch_alter_table("auth_sessions") as batch_op:
        batch_op.drop_index("ix_auth_sessions_csrf_digest")
        batch_op.drop_column("csrf_expires_at")
        batch_op.drop_column("csrf_digest")
