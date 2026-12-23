"""schema parity for learning_quests and users.role REVIEWER

Revision ID: b8c9d0e1f2a3
Revises: a7b8c9d0e1f2
Create Date: 2026-11-30 21:10:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "b8c9d0e1f2a3"
down_revision: Union[str, Sequence[str], None] = "a7b8c9d0e1f2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

ALLOWED_USER_ROLES = ("STUDENT", "TEACHER", "ADMIN", "REVIEWER")

REQUIRED_LEARNING_QUESTS_COLUMNS = {
    "id",
    "student_id",
    "quest_type",
    "title",
    "description",
    "topic_id",
    "current_progress",
    "target_progress",
    "status",
    "xp_reward",
    "reward_badge_id",
    "quest_metadata",
    "completed_at",
    "expires_at",
    "created_at",
    "updated_at",
}

REQUIRED_LEARNING_QUESTS_INDEXES = {
    "ix_learning_quests_id": ["id"],
    "ix_learning_quests_student_id": ["student_id"],
    "ix_learning_quests_topic_id": ["topic_id"],
    "ix_learning_quests_quest_type": ["quest_type"],
    "ix_learning_quests_status": ["status"],
    "ix_learning_quests_student_status": ["student_id", "status"],
}


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    # 1. Reconcile learning_quests table
    if not inspector.has_table("learning_quests"):
        op.create_table(
            "learning_quests",
            sa.Column("student_id", sa.String(length=36), nullable=False),
            sa.Column("quest_type", sa.String(length=17), nullable=False),
            sa.Column("title", sa.String(length=255), nullable=False),
            sa.Column("description", sa.Text(), nullable=False),
            sa.Column("topic_id", sa.String(length=36), nullable=True),
            sa.Column("current_progress", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("target_progress", sa.Integer(), nullable=False, server_default="1"),
            sa.Column("status", sa.String(length=9), nullable=False, server_default="ACTIVE"),
            sa.Column("xp_reward", sa.Integer(), nullable=False, server_default="20"),
            sa.Column("reward_badge_id", sa.String(length=50), nullable=True),
            sa.Column("quest_metadata", sa.JSON(), nullable=True),
            sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("id", sa.String(length=36), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
            sa.PrimaryKeyConstraint("id"),
            sa.ForeignKeyConstraint(["student_id"], ["student_profiles.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["topic_id"], ["topics.id"], ondelete="SET NULL"),
            sa.CheckConstraint("current_progress >= 0", name="chk_quest_current_progress_non_negative"),
            sa.CheckConstraint("target_progress >= 1", name="chk_quest_target_progress_positive"),
            sa.CheckConstraint("xp_reward >= 0", name="chk_quest_xp_reward_non_negative"),
        )
        for idx_name, cols in REQUIRED_LEARNING_QUESTS_INDEXES.items():
            op.create_index(idx_name, "learning_quests", cols, unique=False)
    else:
        existing_cols = {col["name"] for col in inspector.get_columns("learning_quests")}
        missing_cols = REQUIRED_LEARNING_QUESTS_COLUMNS - existing_cols
        if missing_cols:
            raise RuntimeError(
                f"Ambiguous historical learning_quests schema: missing required columns {sorted(missing_cols)}"
            )

        fk_targets = {fk.get("referred_table") for fk in inspector.get_foreign_keys("learning_quests")}
        if "student_profiles" not in fk_targets or "topics" not in fk_targets:
            raise RuntimeError(
                f"Ambiguous historical learning_quests schema: missing required foreign keys (found {sorted(fk_targets)})"
            )

        existing_indexes = {idx["name"] for idx in inspector.get_indexes("learning_quests")}
        for idx_name, cols in REQUIRED_LEARNING_QUESTS_INDEXES.items():
            if idx_name not in existing_indexes:
                op.create_index(idx_name, "learning_quests", cols, unique=False)

    # 2. Align users.role to support REVIEWER (8 chars) while preserving all existing user records
    invalid_role_count = bind.execute(
        sa.text(
            "SELECT COUNT(*) FROM users WHERE role IS NULL OR CAST(role AS TEXT) NOT IN ('STUDENT', 'TEACHER', 'ADMIN', 'REVIEWER')"
        )
    ).scalar()
    if invalid_role_count and invalid_role_count > 0:
        raise RuntimeError(
            f"Refusing to migrate users.role: found {invalid_role_count} rows with unsupported role values."
        )

    if bind.dialect.name == "postgresql":
        # Support both native enum (if present) and VARCHAR(8)
        col_info = next((c for c in inspector.get_columns("users") if c["name"] == "role"), None)
        if col_info and hasattr(col_info.get("type"), "name") and getattr(col_info.get("type"), "name", "") == "userrole":
            op.execute("ALTER TYPE userrole ADD VALUE IF NOT EXISTS 'REVIEWER'")
        else:
            op.alter_column(
                "users",
                "role",
                existing_type=sa.String(length=7),
                type_=sa.String(length=8),
                existing_nullable=False,
                nullable=False,
            )
    else:
        with op.batch_alter_table("users", schema=None) as batch_op:
            batch_op.alter_column(
                "role",
                existing_type=sa.String(length=7),
                type_=sa.String(length=8),
                existing_nullable=False,
                nullable=False,
            )


def downgrade() -> None:
    bind = op.get_bind()

    # Safe non-destructive downgrade policy:
    # 1. Never drop learning_quests or delete historical learning quest rows.
    # 2. Refuse lossy truncation if any REVIEWER account exists.
    reviewer_count = bind.execute(
        sa.text("SELECT COUNT(*) FROM users WHERE CAST(role AS TEXT) = 'REVIEWER'")
    ).scalar()
    if reviewer_count and reviewer_count > 0:
        raise RuntimeError(
            f"Cannot safely downgrade users.role while {reviewer_count} REVIEWER account(s) exist. "
            "Restore from verified backup instead."
        )

    if bind.dialect.name != "postgresql":
        with op.batch_alter_table("users", schema=None) as batch_op:
            batch_op.alter_column(
                "role",
                existing_type=sa.String(length=8),
                type_=sa.String(length=7),
                existing_nullable=False,
                nullable=False,
            )
