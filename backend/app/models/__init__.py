# Import all models so SQLModel.metadata registers them for Alembic autogenerate.
from app.models.artifact import Artifact  # noqa: F401
from app.models.base import BaseUUIDModel  # noqa: F401
from app.models.episode import Episode  # noqa: F401
from app.models.episode_topic import EpisodeTopic  # noqa: F401
from app.models.message import Message  # noqa: F401
from app.models.refresh_token import RefreshToken  # noqa: F401
from app.models.session import Session  # noqa: F401
from app.models.transcript_chunk import TranscriptChunk  # noqa: F401
from app.models.user import User  # noqa: F401
