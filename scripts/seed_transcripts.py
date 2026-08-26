#!/usr/bin/env python3
"""Seed Lenny transcript corpus — wrapper around app.rag.seed."""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"


def main() -> None:
    cmd = [sys.executable, "-m", "app.rag.seed", *sys.argv[1:]]
    subprocess.run(cmd, cwd=BACKEND, check=True)


if __name__ == "__main__":
    main()
