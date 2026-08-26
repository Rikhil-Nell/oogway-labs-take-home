#!/usr/bin/env python3
"""Download pre-built RAG seed bundle into ./data/seed."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(BACKEND))

from app.rag.seed_bundle import bundle_is_ready, download_seed_bundle  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="Download pre-built RAG seed bundle.")
    parser.add_argument("--force", action="store_true", help="Re-download even if present")
    args = parser.parse_args()

    path = download_seed_bundle(force=args.force)
    if path is None:
        print(
            "No seed bundle source configured.\n"
            "Set SEED_BUNDLE_URL or SEED_BUNDLE_HF_REPO in .env, or build locally:\n"
            "  .\\scripts\\build-seed-bundle.ps1",
            file=sys.stderr,
        )
        raise SystemExit(1)

    if bundle_is_ready():
        print(f"Seed bundle ready under data/seed/")
    else:
        print(f"Downloaded archive: {path}")


if __name__ == "__main__":
    main()
