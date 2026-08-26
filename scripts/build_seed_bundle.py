#!/usr/bin/env python3
"""Build pre-built RAG seed tarball from a populated Postgres (maintainer only).

Requires:
  - Docker DB running with full ingest complete (303 episodes)
  - postgresql-client (`pg_dump`) on PATH
  - DATABASE_* in .env pointing at that DB

One-time cost: you already paid the embed time during ingest (~60–120 min CPU).
Bundle size: ~50–100 MB compressed. Evaluators restore in ~2–5 min.
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(BACKEND))

from app.core.logging import configure_logging  # noqa: E402
from app.db.database import AsyncSessionLocal  # noqa: E402
from app.rag.ingest import episode_count  # noqa: E402
from app.rag.seed_bundle import build_seed_bundle  # noqa: E402
from app.rag.tools import rag_status  # noqa: E402


async def _counts() -> dict[str, int]:
    async with AsyncSessionLocal() as session:
        eps = await episode_count(session)
        if eps == 0:
            raise RuntimeError(
                "No episodes in database — run full ingest first:\n"
                "  .\\scripts\\seed-transcripts.ps1"
            )
        stats = await rag_status(session)
        return stats


def main() -> None:
    configure_logging()
    parser = argparse.ArgumentParser(description="Build RAG seed tarball from Postgres")
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Output .tar.gz path (default: data/seed/lenny-rag-seed-v1.tar.gz)",
    )
    args = parser.parse_args()

    stats = asyncio.run(_counts())
    archive = build_seed_bundle(
        output_path=args.output,
        episodes=stats["episodes"],
        chunks=stats["chunks"],
        topics=stats["topics"],
    )
    print(f"Built seed bundle: {archive}")
    print("Upload to HuggingFace and set SEED_BUNDLE_HF_REPO in .env for evaluators.")


if __name__ == "__main__":
    main()
