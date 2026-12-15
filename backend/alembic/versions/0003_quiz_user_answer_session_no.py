"""quiz: drop user_answer, unique session_no

Revision ID: 0003_quiz_session_no
Revises: 0002_product_auth_upload
Create Date: 2026-11-28

FIX-12: docs plan §4 says the answer column stores the correct answer only;
the learner's submission is not persisted (is_correct is enough).
FIX-22: make (user_id, document_id, session_no) unique so concurrent session
creation cannot allocate the same session number twice.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003_quiz_session_no"
down_revision: str | None = "0002_product_auth_upload"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.drop_column("quizzes", "user_answer")
    op.add_column("quizzes", sa.Column("partial_score", sa.Float(), nullable=True))
    op.create_unique_constraint(
        "uq_sessions_user_document_no",
        "sessions",
        ["user_id", "document_id", "session_no"],
    )


def downgrade() -> None:
    op.drop_constraint("uq_sessions_user_document_no", "sessions", type_="unique")
    op.drop_column("quizzes", "partial_score")
    op.add_column("quizzes", sa.Column("user_answer", sa.Text(), nullable=True))
