"""product auth + upload: schema v3

Revision ID: 0002_product_auth_upload
Revises: 0001_initial_schema
Create Date: 2026-11-10

Transforms the v1 baseline (learners, difficulty_level, sessions.learner_id)
into schema v3 from docs/DATA_CONTRACT.md.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002_product_auth_upload"
down_revision: str | None = "0001_initial_schema"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

user_role = sa.Enum("learner", "admin", name="user_role")
document_visibility = sa.Enum("private", "public", name="document_visibility")
document_status = sa.Enum("pending", "processing", "ready", "failed", name="document_status")
job_status = sa.Enum("queued", "processing", "ready", "failed", "cancelled", name="job_status")
content_type = sa.Enum("summary", "explanation", "quiz", "term", name="content_type")
feedback_type = sa.Enum("helpful", "not_helpful", "skipped", name="feedback_type")
intrinsic_confidence = sa.Enum("low", "medium", "high", "na", name="intrinsic_confidence")


def upgrade() -> None:
    bind = op.get_bind()
    # Enums used only in add_column must be created explicitly; those used in
    # create_table below are auto-created by SQLAlchemy (so must NOT be pre-created).
    for enum in (
        document_visibility,
        document_status,
        feedback_type,
        intrinsic_confidence,
    ):
        enum.create(bind, checkfirst=True)

    op.create_table(
        "users",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("email", sa.String(320), nullable=False, unique=True),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("display_name", sa.String(120), nullable=True),
        sa.Column("role", user_role, nullable=False, server_default="learner"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("reading_speed_wpm", sa.Float(), nullable=False, server_default="230"),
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
        sa.CheckConstraint("threshold >= 3 AND threshold <= 8", name="ck_users_threshold"),
    )
    op.create_index("ix_users_email", "users", ["email"])

    op.create_table(
        "refresh_tokens",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("secret_hash", sa.String(64), nullable=False, unique=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("replaced_by_id", sa.Uuid(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )
    op.create_index("ix_refresh_tokens_user_id", "refresh_tokens", ["user_id"])

    # ---- documents: ownership + storage ----
    op.add_column("documents", sa.Column("owner_id", sa.Uuid(), nullable=True))
    op.add_column("documents", sa.Column("storage_path", sa.String(500), nullable=True))
    op.add_column("documents", sa.Column("original_filename", sa.String(500), nullable=True))
    op.add_column("documents", sa.Column("size_bytes", sa.Integer(), nullable=True))
    op.add_column(
        "documents",
        sa.Column("visibility", document_visibility, nullable=False, server_default="private"),
    )
    op.add_column(
        "documents",
        sa.Column("status", document_status, nullable=False, server_default="pending"),
    )
    op.create_foreign_key(
        "fk_documents_owner_id_users",
        "documents",
        "users",
        ["owner_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index("ix_documents_owner_id", "documents", ["owner_id"])
    op.create_index("ix_documents_owner_status", "documents", ["owner_id", "status"])
    op.create_unique_constraint("uq_documents_owner_sha256", "documents", ["owner_id", "sha256"])
    op.create_check_constraint(
        "ck_documents_split", "documents", "split IN ('train', 'test') OR split IS NULL"
    )

    # ---- ingest_jobs ----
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
            "user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("status", job_status, nullable=False, server_default="queued"),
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
        sa.CheckConstraint("progress >= 0 AND progress <= 100", name="ck_ingest_jobs_progress"),
    )
    op.create_index("ix_ingest_jobs_document_id", "ingest_jobs", ["document_id"])
    op.create_index("ix_ingest_jobs_status", "ingest_jobs", ["status"])
    op.create_index("ix_ingest_jobs_user_id", "ingest_jobs", ["user_id"])

    # ---- paragraphs: page/bbox/level ----
    op.add_column(
        "paragraphs",
        sa.Column("page_no", sa.Integer(), nullable=False, server_default="1"),
    )
    op.add_column("paragraphs", sa.Column("bbox", sa.JSON(), nullable=True))
    op.alter_column("paragraphs", "difficulty_level", new_column_name="intrinsic_level")
    op.add_column(
        "paragraphs", sa.Column("intrinsic_confidence", intrinsic_confidence, nullable=True)
    )
    op.add_column("paragraphs", sa.Column("model_used", sa.String(20), nullable=True))
    op.add_column(
        "paragraphs",
        sa.Column("is_prose", sa.Boolean(), nullable=False, server_default=sa.text("true")),
    )

    # ---- contents ----
    op.create_table(
        "contents",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "paragraph_id",
            sa.Uuid(),
            sa.ForeignKey("paragraphs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("type", content_type, nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("citation", sa.Text(), nullable=True),
        sa.Column("citations", sa.JSON(), nullable=True),
        sa.Column("is_valid", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("model", sa.String(80), nullable=True),
        sa.Column("prompt_version", sa.String(20), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )
    op.create_index("ix_contents_paragraph_id", "contents", ["paragraph_id"])
    op.create_index(
        "uq_contents_paragraph_type_valid",
        "contents",
        ["paragraph_id", "type"],
        unique=True,
        postgresql_where=sa.text("is_valid"),
    )

    # ---- sessions: user_id ----
    op.add_column("sessions", sa.Column("user_id", sa.Uuid(), nullable=True))
    op.add_column(
        "sessions", sa.Column("session_no", sa.Integer(), nullable=False, server_default="1")
    )
    op.create_foreign_key(
        "fk_sessions_user_id_users",
        "sessions",
        "users",
        ["user_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_index("ix_sessions_user_id", "sessions", ["user_id"])
    op.drop_index("ix_sessions_learner_id", table_name="sessions")
    op.drop_constraint("sessions_learner_id_fkey", "sessions", type_="foreignkey")
    op.drop_column("sessions", "learner_id")
    op.create_check_constraint(
        "ck_sessions_initial_threshold",
        "sessions",
        "initial_threshold >= 3 AND initial_threshold <= 8",
    )

    # ---- suggestions ----
    op.add_column("suggestions", sa.Column("content_id", sa.Uuid(), nullable=True))
    op.add_column("suggestions", sa.Column("feedback", feedback_type, nullable=True))
    op.create_foreign_key(
        "fk_suggestions_content_id_contents",
        "suggestions",
        "contents",
        ["content_id"],
        ["id"],
        ondelete="SET NULL",
    )

    # ---- quizzes ----
    op.add_column("quizzes", sa.Column("user_answer", sa.Text(), nullable=True))
    op.create_unique_constraint(
        "uq_quiz_session_para_round", "quizzes", ["session_id", "paragraph_id", "round_no"]
    )

    # ---- drop learners ----
    op.drop_table("learners")


def downgrade() -> None:
    op.create_table(
        "learners",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("display_name", sa.String(120), nullable=True),
        sa.Column("reading_speed_wpm", sa.Float(), nullable=True),
        sa.Column("threshold", sa.Integer(), nullable=False, server_default=sa.text("4")),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )

    op.drop_constraint("uq_quiz_session_para_round", "quizzes", type_="unique")
    op.drop_column("quizzes", "user_answer")

    op.drop_constraint("fk_suggestions_content_id_contents", "suggestions", type_="foreignkey")
    op.drop_column("suggestions", "feedback")
    op.drop_column("suggestions", "content_id")

    op.drop_constraint("ck_sessions_initial_threshold", "sessions", type_="check")
    op.add_column("sessions", sa.Column("learner_id", sa.Uuid(), nullable=True))
    op.create_foreign_key(
        "sessions_learner_id_fkey",
        "sessions",
        "learners",
        ["learner_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.drop_index("ix_sessions_user_id", table_name="sessions")
    op.drop_constraint("fk_sessions_user_id_users", "sessions", type_="foreignkey")
    op.drop_column("sessions", "session_no")
    op.drop_column("sessions", "user_id")
    op.create_index("ix_sessions_learner_id", "sessions", ["learner_id"])

    op.drop_table("contents")

    op.drop_column("paragraphs", "is_prose")
    op.drop_column("paragraphs", "model_used")
    op.drop_column("paragraphs", "intrinsic_confidence")
    op.alter_column("paragraphs", "intrinsic_level", new_column_name="difficulty_level")
    op.drop_column("paragraphs", "bbox")
    op.drop_column("paragraphs", "page_no")

    op.drop_table("ingest_jobs")

    op.drop_constraint("ck_documents_split", "documents", type_="check")
    op.drop_constraint("uq_documents_owner_sha256", "documents", type_="unique")
    op.drop_index("ix_documents_owner_status", table_name="documents")
    op.drop_index("ix_documents_owner_id", table_name="documents")
    op.drop_constraint("fk_documents_owner_id_users", "documents", type_="foreignkey")
    op.drop_column("documents", "status")
    op.drop_column("documents", "visibility")
    op.drop_column("documents", "size_bytes")
    op.drop_column("documents", "original_filename")
    op.drop_column("documents", "storage_path")
    op.drop_column("documents", "owner_id")

    op.drop_table("refresh_tokens")
    op.drop_table("users")

    bind = op.get_bind()
    # drop_table does not drop PostgreSQL enum types, so remove every v3 enum
    # explicitly (checkfirst keeps this idempotent).
    for enum in (
        intrinsic_confidence,
        feedback_type,
        content_type,
        job_status,
        document_status,
        document_visibility,
        user_role,
    ):
        enum.drop(bind, checkfirst=True)
