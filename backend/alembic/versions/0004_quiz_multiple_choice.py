"""quiz: add multiple_choice reading comprehension question type

Revision ID: 0004_quiz_multiple_choice
Revises: 0003_quiz_session_no
Create Date: 2026-12-15
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0004_quiz_multiple_choice"
down_revision: str | None = "0003_quiz_session_no"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.get_context().autocommit_block():
        op.execute("ALTER TYPE question_type ADD VALUE IF NOT EXISTS 'multiple_choice'")


def downgrade() -> None:
    # PostgreSQL cannot drop a single value from an enum without recreating the
    # type; leaving the unused value keeps upgrade/downgrade/upgrade idempotent.
    pass
