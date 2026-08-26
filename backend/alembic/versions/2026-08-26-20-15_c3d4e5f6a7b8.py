"""Add RAG tables: episodes, episode_topics, transcript_chunks + pgvector."""

from typing import Sequence, Union

import sqlalchemy as sa
import sqlmodel
from alembic import op
from pgvector.sqlalchemy import Vector

revision: str = "c3d4e5f6a7b8"
down_revision: Union[str, Sequence[str], None] = "b2c3d4e5f6a7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    op.create_table(
        "episodes",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("slug", sqlmodel.sql.sqltypes.AutoString(length=120), nullable=False),
        sa.Column("guest", sqlmodel.sql.sqltypes.AutoString(length=255), nullable=False),
        sa.Column("title", sqlmodel.sql.sqltypes.AutoString(length=500), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("publish_date", sa.Date(), nullable=True),
        sa.Column("youtube_url", sqlmodel.sql.sqltypes.AutoString(length=500), nullable=True),
        sa.Column("video_id", sqlmodel.sql.sqltypes.AutoString(length=64), nullable=True),
        sa.Column("duration_seconds", sa.Integer(), nullable=True),
        sa.Column("duration", sqlmodel.sql.sqltypes.AutoString(length=64), nullable=True),
        sa.Column("view_count", sa.Integer(), nullable=True),
        sa.Column("channel", sqlmodel.sql.sqltypes.AutoString(length=255), nullable=True),
        sa.Column("source_path", sqlmodel.sql.sqltypes.AutoString(length=500), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("slug", name="uq_episodes_slug"),
    )
    op.create_index("ix_episodes_id", "episodes", ["id"], unique=False)
    op.create_index("ix_episodes_slug", "episodes", ["slug"], unique=True)
    op.create_index("ix_episodes_publish_date", "episodes", ["publish_date"], unique=False)
    op.create_index("ix_episodes_guest", "episodes", ["guest"], unique=False)

    op.create_table(
        "episode_topics",
        sa.Column("episode_id", sa.Uuid(), nullable=False),
        sa.Column("topic_slug", sqlmodel.sql.sqltypes.AutoString(length=120), nullable=False),
        sa.ForeignKeyConstraint(["episode_id"], ["episodes.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("episode_id", "topic_slug"),
        sa.UniqueConstraint("episode_id", "topic_slug", name="uq_episode_topics_pair"),
    )
    op.create_index("ix_episode_topics_topic_slug", "episode_topics", ["topic_slug"], unique=False)

    op.create_table(
        "transcript_chunks",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("episode_id", sa.Uuid(), nullable=False),
        sa.Column("chunk_index", sa.Integer(), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("embedding", Vector(768), nullable=False),
        sa.ForeignKeyConstraint(["episode_id"], ["episodes.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("episode_id", "chunk_index", name="uq_transcript_chunks_episode_idx"),
    )
    op.create_index("ix_transcript_chunks_id", "transcript_chunks", ["id"], unique=False)
    op.create_index("ix_transcript_chunks_episode_id", "transcript_chunks", ["episode_id"], unique=False)
    op.execute(
        "CREATE INDEX ix_transcript_chunks_embedding_hnsw ON transcript_chunks "
        "USING hnsw (embedding vector_cosine_ops)"
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.execute("DROP INDEX IF EXISTS ix_transcript_chunks_embedding_hnsw")
    op.drop_index("ix_transcript_chunks_episode_id", table_name="transcript_chunks")
    op.drop_index("ix_transcript_chunks_id", table_name="transcript_chunks")
    op.drop_table("transcript_chunks")

    op.drop_index("ix_episode_topics_topic_slug", table_name="episode_topics")
    op.drop_table("episode_topics")

    op.drop_index("ix_episodes_guest", table_name="episodes")
    op.drop_index("ix_episodes_publish_date", table_name="episodes")
    op.drop_index("ix_episodes_slug", table_name="episodes")
    op.drop_index("ix_episodes_id", table_name="episodes")
    op.drop_table("episodes")
