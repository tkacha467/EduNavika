"""merge auth security and student language migration heads

Revision ID: f6a7b8c9d0e1
Revises: e5f6a7b8c9d0, ccbefc4090d1
Create Date: 2026-11-26 22:10:00.000000

Unifies the parallel branches forked at b2c3d4e5f6a7:
- e5f6a7b8c9d0 (auth_sessions, session-bound CSRF, users.token_version)
- ccbefc4090d1 (student_profiles.preferred_language)
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa


revision: str = "f6a7b8c9d0e1"
down_revision: Union[str, Sequence[str], None] = ("e5f6a7b8c9d0", "ccbefc4090d1")
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
