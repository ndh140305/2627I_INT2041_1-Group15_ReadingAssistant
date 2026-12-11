"""product auth and upload schema

Revision ID: 0002_product_auth_upload
Revises: 0001_initial_schema
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0002_product_auth_upload"
down_revision: str | None = "0001_initial_schema"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("CREATE TYPE user_role AS ENUM ('learner', 'admin')")
    op.execute("CREATE TYPE document_visibility AS ENUM ('private', 'public')")
    op.execute("CREATE TYPE document_status AS ENUM ('pending', 'processing', 'ready', 'failed')")
    op.execute("CREATE TYPE job_status AS ENUM ('queued', 'processing', 'ready', 'failed')")
    op.execute("CREATE TYPE content_type AS ENUM ('summary', 'explanation', 'quiz', 'term')")
    op.execute("CREATE TYPE feedback_type AS ENUM ('helpful', 'not_helpful', 'skipped')")

    op.create_table(
        "users",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("email", sa.String(320), nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("display_name", sa.String(120), nullable=True),
        sa.Column(
            "role",
            postgresql.ENUM("learner", "admin", name="user_role", create_type=False),
            nullable=False,
            server_default="learner",
        ),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("reading_speed_wpm", sa.Float(), nullable=True),
        sa.Column("threshold", sa.Integer(), nullable=False, server_default="4"),
        sa.Column("ai_generation_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("ai_generation_reset_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.CheckConstraint("threshold BETWEEN 3 AND 8", name="ck_users_threshold"),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)

    op.create_table(
        "refresh_tokens",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("token_hash", sa.String(64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )
    op.create_index("ix_refresh_tokens_token_hash", "refresh_tokens", ["token_hash"], unique=True)
    op.create_index("ix_refresh_tokens_user_id", "refresh_tokens", ["user_id"])

    op.add_column("documents", sa.Column("owner_id", sa.Uuid(), nullable=True))
    op.create_foreign_key(
        "fk_documents_owner_id_users",
        "documents",
        "users",
        ["owner_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.add_column("documents", sa.Column("original_filename", sa.String(255), nullable=True))
    op.add_column("documents", sa.Column("storage_path", sa.String(500), nullable=True))
    op.add_column("documents", sa.Column("size_bytes", sa.Integer(), nullable=True))
    op.add_column(
        "documents",
        sa.Column(
            "visibility",
            postgresql.ENUM("private", "public", name="document_visibility", create_type=False),
            nullable=False,
            server_default="private",
        ),
    )
    op.add_column(
        "documents",
        sa.Column(
            "status",
            postgresql.ENUM(
                "pending",
                "processing",
                "ready",
                "failed",
                name="document_status",
                create_type=False,
            ),
            nullable=False,
            server_default="pending",
        ),
    )
    op.create_index("ix_documents_owner_id", "documents", ["owner_id"])
    op.create_index("ix_documents_owner_status", "documents", ["owner_id", "status"])
    op.create_check_constraint(
        "ck_documents_split", "documents", "split IS NULL OR split IN ('train', 'test')"
    )

    op.create_table(
        "ingest_jobs",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "document_id",
            sa.Uuid(),
            sa.ForeignKey("documents.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column(
            "status",
            postgresql.ENUM(
                "queued", "processing", "ready", "failed", name="job_status", create_type=False
            ),
            nullable=False,
            server_default="queued",
        ),
        sa.Column("stage", sa.String(50), nullable=True),
        sa.Column("progress", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.CheckConstraint("progress BETWEEN 0 AND 100", name="ck_ingest_jobs_progress"),
    )
    op.create_index("ix_ingest_jobs_document_id", "ingest_jobs", ["document_id"])
    op.create_index("ix_ingest_jobs_user_id", "ingest_jobs", ["user_id"])

    op.add_column("sessions", sa.Column("user_id", sa.Uuid(), nullable=True))
    op.drop_constraint("sessions_learner_id_fkey", "sessions", type_="foreignkey")
    op.drop_index("ix_sessions_learner_id", table_name="sessions")
    op.drop_column("sessions", "learner_id")
    op.create_foreign_key(
        "fk_sessions_user_id_users", "sessions", "users", ["user_id"], ["id"], ondelete="CASCADE"
    )
    op.add_column(
        "sessions", sa.Column("session_no", sa.Integer(), nullable=False, server_default="1")
    )
    op.add_column(
        "sessions",
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )
    op.create_check_constraint(
        "ck_sessions_init_threshold", "sessions", "initial_threshold BETWEEN 3 AND 8"
    )
    op.alter_column("sessions", "user_id", nullable=False)
    op.create_index("ix_sessions_user_id", "sessions", ["user_id"])

    op.add_column(
        "paragraphs", sa.Column("page_no", sa.Integer(), nullable=False, server_default="1")
    )
    op.add_column("paragraphs", sa.Column("bbox", postgresql.JSONB(), nullable=True))
    op.alter_column("paragraphs", "difficulty_level", new_column_name="intrinsic_level")
    op.create_check_constraint(
        "ck_paragraphs_score",
        "paragraphs",
        "intrinsic_score IS NULL OR intrinsic_score BETWEEN 0 AND 1",
    )
    op.create_check_constraint(
        "ck_paragraphs_char_order",
        "paragraphs",
        "char_start IS NULL OR char_end IS NULL OR char_start <= char_end",
    )
    op.create_index("ix_paragraphs_page_no", "paragraphs", ["page_no"])

    op.create_table(
        "contents",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "paragraph_id",
            sa.Uuid(),
            sa.ForeignKey("paragraphs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "type",
            postgresql.ENUM(
                "summary", "explanation", "quiz", "term", name="content_type", create_type=False
            ),
            nullable=False,
        ),
        sa.Column("target", sa.String(200), nullable=True),
        sa.Column(
            "question_type",
            postgresql.ENUM(
                "fill_blank", "true_false", "matching", name="question_type", create_type=False
            ),
            nullable=True,
        ),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column(
            "citations", postgresql.JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")
        ),
        sa.Column("options", postgresql.JSONB(), nullable=True),
        sa.Column("answer", sa.Text(), nullable=True),
        sa.Column("source_sentence", sa.Text(), nullable=True),
        sa.Column("model", sa.String(100), nullable=True),
        sa.Column("prompt_version", sa.String(50), nullable=True),
        sa.Column("is_valid", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )
    op.create_index("ix_contents_paragraph_id", "contents", ["paragraph_id"])

    op.execute(
        "CREATE INDEX uq_contents_para_type ON contents (paragraph_id, type) WHERE type IN ('summary', 'explanation')"
    )
    op.execute(
        "CREATE UNIQUE INDEX uq_contents_term ON contents (paragraph_id, type, target) WHERE type = 'term'"
    )

    op.drop_index("ix_suggestions_paragraph_id", table_name="suggestions")
    op.drop_column("suggestions", "paragraph_id")
    op.drop_column("suggestions", "type")
    op.drop_column("suggestions", "content")
    op.drop_column("suggestions", "citation")
    op.drop_column("suggestions", "is_valid")
    op.add_column("suggestions", sa.Column("content_id", sa.Uuid(), nullable=True))
    op.create_foreign_key(
        "fk_suggestions_content_id_contents",
        "suggestions",
        "contents",
        ["content_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.add_column(
        "suggestions",
        sa.Column(
            "feedback",
            postgresql.ENUM(
                "helpful", "not_helpful", "skipped", name="feedback_type", create_type=False
            ),
            nullable=True,
        ),
    )
    op.add_column(
        "suggestions",
        sa.Column(
            "shown_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")
        ),
    )
    op.create_index("ix_suggestions_content_id", "suggestions", ["content_id"])
    op.create_unique_constraint(
        "uq_suggestions_session_content", "suggestions", ["session_id", "content_id"]
    )

    op.drop_index("ix_quizzes_paragraph_id", table_name="quizzes")
    op.drop_column("quizzes", "paragraph_id")
    op.drop_column("quizzes", "question_type")
    op.drop_column("quizzes", "question")
    op.drop_column("quizzes", "options")
    op.drop_column("quizzes", "answer")
    op.drop_column("quizzes", "source_sentence")
    op.add_column("quizzes", sa.Column("content_id", sa.Uuid(), nullable=True))
    op.create_foreign_key(
        "fk_quizzes_content_id_contents",
        "quizzes",
        "contents",
        ["content_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.add_column("quizzes", sa.Column("selected_answer", sa.Text(), nullable=True))
    op.add_column("quizzes", sa.Column("answered_at", sa.DateTime(timezone=True), nullable=True))
    op.create_unique_constraint(
        "uq_quizzes_session_content_round", "quizzes", ["session_id", "content_id", "round_no"]
    )
    op.create_check_constraint("ck_quizzes_round", "quizzes", "round_no IN (1, 2)")
    op.create_index("ix_quizzes_content_id", "quizzes", ["content_id"])

    op.drop_table("learners")


def downgrade() -> None:
    op.drop_constraint("ck_documents_split", "documents", type_="check")
    op.drop_constraint("uq_quizzes_session_content_round", "quizzes", type_="unique")
    op.drop_constraint("ck_quizzes_round", "quizzes", type_="check")
    op.drop_index("ix_quizzes_content_id", table_name="quizzes")
    op.drop_constraint("fk_quizzes_content_id_contents", "quizzes", type_="foreignkey")
    op.drop_column("quizzes", "answered_at")
    op.drop_column("quizzes", "selected_answer")
    op.drop_column("quizzes", "content_id")
    op.add_column("quizzes", sa.Column("paragraph_id", sa.Uuid(), nullable=True))
    op.add_column(
        "quizzes",
        sa.Column(
            "question_type",
            sa.Enum("fill_blank", "true_false", "matching", name="question_type"),
            nullable=True,
        ),
    )
    op.add_column("quizzes", sa.Column("question", sa.Text(), nullable=True))
    op.add_column("quizzes", sa.Column("options", postgresql.JSONB(), nullable=True))
    op.add_column("quizzes", sa.Column("answer", sa.Text(), nullable=True))
    op.add_column("quizzes", sa.Column("source_sentence", sa.Text(), nullable=True))
    op.create_index("ix_quizzes_paragraph_id", "quizzes", ["paragraph_id"])

    op.drop_constraint("uq_suggestions_session_content", "suggestions", type_="unique")
    op.drop_index("ix_suggestions_content_id", table_name="suggestions")
    op.drop_constraint("fk_suggestions_content_id_contents", "suggestions", type_="foreignkey")
    op.drop_column("suggestions", "shown_at")
    op.drop_column("suggestions", "feedback")
    op.drop_column("suggestions", "content_id")
    op.add_column("suggestions", sa.Column("paragraph_id", sa.Uuid(), nullable=True))
    op.add_column(
        "suggestions",
        sa.Column(
            "type",
            postgresql.ENUM(
                "summary", "explanation", "quiz", "term", name="suggestion_type", create_type=False
            ),
            nullable=True,
        ),
    )
    op.add_column("suggestions", sa.Column("content", sa.Text(), nullable=True))
    op.add_column("suggestions", sa.Column("citation", sa.Text(), nullable=True))
    op.add_column(
        "suggestions",
        sa.Column("is_valid", sa.Boolean(), nullable=False, server_default=sa.text("true")),
    )
    op.create_index("ix_suggestions_paragraph_id", "suggestions", ["paragraph_id"])
    op.drop_table("contents")
    op.drop_index("ix_paragraphs_page_no", table_name="paragraphs")
    op.drop_constraint("ck_paragraphs_score", "paragraphs", type_="check")
    op.drop_constraint("ck_paragraphs_char_order", "paragraphs", type_="check")
    op.alter_column("paragraphs", "intrinsic_level", new_column_name="difficulty_level")
    op.drop_column("paragraphs", "bbox")
    op.drop_column("paragraphs", "page_no")
    op.drop_constraint("ck_sessions_init_threshold", "sessions", type_="check")
    op.drop_index("ix_sessions_user_id", table_name="sessions")
    op.drop_constraint("fk_sessions_user_id_users", "sessions", type_="foreignkey")
    op.create_table(
        "learners",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("display_name", sa.String(120), nullable=True),
        sa.Column("reading_speed_wpm", sa.Float(), nullable=True),
        sa.Column("threshold", sa.Integer(), nullable=False, server_default="4"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )
    op.execute(
        "INSERT INTO learners (id, display_name, reading_speed_wpm, threshold, created_at) SELECT id, display_name, reading_speed_wpm, threshold, created_at FROM users"
    )
    op.drop_column("sessions", "updated_at")
    op.drop_column("sessions", "session_no")
    op.add_column("sessions", sa.Column("learner_id", sa.Uuid(), nullable=True))
    op.execute("UPDATE sessions SET learner_id = user_id")
    op.drop_column("sessions", "user_id")
    op.alter_column("sessions", "learner_id", nullable=False)
    op.create_foreign_key(
        "sessions_learner_id_fkey",
        "sessions",
        "learners",
        ["learner_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_index("ix_sessions_learner_id", "sessions", ["learner_id"])
    op.drop_table("ingest_jobs")
    op.drop_index("ix_documents_owner_status", table_name="documents")
    op.drop_index("ix_documents_owner_id", table_name="documents")
    op.drop_column("documents", "status")
    op.drop_column("documents", "visibility")
    op.drop_column("documents", "size_bytes")
    op.drop_column("documents", "storage_path")
    op.drop_column("documents", "original_filename")
    op.drop_column("documents", "owner_id")
    op.drop_table("refresh_tokens")
    op.drop_index("ix_users_email", table_name="users")
    op.drop_table("users")
    op.execute("DROP TYPE feedback_type")
    op.execute("DROP TYPE content_type")
    op.execute("DROP TYPE job_status")
    op.execute("DROP TYPE document_status")
    op.execute("DROP TYPE document_visibility")
    op.execute("DROP TYPE user_role")
