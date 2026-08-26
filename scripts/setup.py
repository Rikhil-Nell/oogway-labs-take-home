#!/usr/bin/env python3
"""Unified first-time setup - parallel downloads with a Rich terminal UI.

Run from repo root:
    .\\scripts\\setup.ps1
    ./scripts/setup.sh

Delegates to backend-scoped scripts (models, seed) while keeping a single entrypoint.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
BACKEND = REPO_ROOT / "backend"
SCRIPTS = REPO_ROOT / "scripts"


class TaskStatus(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    DONE = "done"
    SKIPPED = "skipped"
    FAILED = "failed"
    WARN = "warn"


@dataclass
class SetupTask:
    key: str
    title: str
    size_hint: str
    eta_hint: str
    status: TaskStatus = TaskStatus.PENDING
    detail: str = ""


def _uv_run(script: str, extra_args: list[str] | None = None) -> subprocess.CompletedProcess:
    cmd = ["uv", "run", "python", str(SCRIPTS / script), *(extra_args or [])]
    return subprocess.run(cmd, cwd=BACKEND, env=os.environ.copy(), capture_output=True, text=True)


def _ensure_env_file() -> None:
    env_path = REPO_ROOT / ".env"
    example = REPO_ROOT / ".env.example"
    if not env_path.exists() and example.exists():
        env_path.write_text(example.read_text(encoding="utf-8"), encoding="utf-8")


def _sync_backend() -> None:
    subprocess.run(
        ["uv", "sync", "--extra", "rag", "--extra", "setup", "--extra", "agent"],
        cwd=BACKEND,
        check=True,
    )


def _task_chat(force: bool) -> tuple[str, TaskStatus, str]:
    args = ["--chat-only"]
    if force:
        args.append("--force")
    result = _uv_run("download_models.py", args)
    if result.returncode == 0:
        return ("chat", TaskStatus.DONE, "Qwen GGUF ready")
    return ("chat", TaskStatus.FAILED, result.stderr.strip() or result.stdout.strip())


def _task_embed(force: bool) -> tuple[str, TaskStatus, str]:
    args = ["--embed-only"]
    if force:
        args.append("--force")
    result = _uv_run("download_models.py", args)
    if result.returncode == 0:
        return ("embed", TaskStatus.DONE, "Jina embeddings ready")
    return ("embed", TaskStatus.FAILED, result.stderr.strip() or result.stdout.strip())


def _task_seed(force: bool, skip_seed: bool) -> tuple[str, TaskStatus, str]:
    if skip_seed:
        return ("seed", TaskStatus.SKIPPED, "Skipped (--no-seed)")
    args = []
    if force:
        args.append("--force")
    result = _uv_run("download_seed.py", args)
    if result.returncode == 0:
        return ("seed", TaskStatus.DONE, "RAG seed bundle ready")
    message = (result.stderr or result.stdout).strip()
    if "No seed bundle source configured" in message:
        return (
            "seed",
            TaskStatus.WARN,
            "Not published yet - API will background-ingest on first start (slow)",
        )
    return ("seed", TaskStatus.FAILED, message)


def _render(tasks: list[SetupTask], *, started_at: float) -> str:
    from rich.console import Group
    from rich.panel import Panel
    from rich.table import Table
    from rich.text import Text

    table = Table(show_header=True, header_style="bold cyan", expand=True)
    table.add_column("Component", ratio=2)
    table.add_column("Size", ratio=1)
    table.add_column("ETA", ratio=1)
    table.add_column("Status", ratio=1)
    table.add_column("Notes", ratio=3)

    status_style = {
        TaskStatus.PENDING: "dim",
        TaskStatus.RUNNING: "yellow",
        TaskStatus.DONE: "green",
        TaskStatus.SKIPPED: "dim",
        TaskStatus.FAILED: "red bold",
        TaskStatus.WARN: "yellow",
    }

    for task in tasks:
        table.add_row(
            task.title,
            task.size_hint,
            task.eta_hint,
            Text(task.status.value, style=status_style.get(task.status, "")),
            task.detail,
        )

    elapsed = int(time.time() - started_at)
    footer = Text(
        f"Elapsed: {elapsed // 60}m {elapsed % 60}s  |  "
        "When done: docker compose up --build",
        style="dim",
    )
    return Panel(
        Group(table, "", footer),
        title="Lenny Growth Assistant - Setup",
        subtitle="Downloading local assets in parallel",
        border_style="blue",
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="First-time setup for Lenny Growth Assistant")
    parser.add_argument("--force", action="store_true", help="Re-download existing assets")
    parser.add_argument("--no-seed", action="store_true", help="Skip RAG seed bundle download")
    parser.add_argument("--chat-only", action="store_true")
    parser.add_argument("--no-chat", action="store_true", help="Skip chat GGUF download")
    args = parser.parse_args()

    try:
        from rich.live import Live
    except ImportError:
        print("Install setup extras: cd backend && uv sync --extra setup --extra rag", file=sys.stderr)
        raise SystemExit(1) from None

    _ensure_env_file()
    _sync_backend()

    tasks = [
        SetupTask("chat", "Chat model (Qwen 3.5 9B Q4_K_M)", "~5.7 GB", "10-30 min"),
        SetupTask("embed", "Embedding model (Jina v5 nano)", "~600 MB", "2-5 min"),
        SetupTask("seed", "RAG seed bundle (all 303 episodes)", "~50-100 MB", "1-3 min"),
    ]
    if args.chat_only:
        tasks = [t for t in tasks if t.key == "chat"]
    elif args.no_chat:
        tasks = [t for t in tasks if t.key != "chat"]
    if args.no_seed:
        tasks = [t for t in tasks if t.key != "seed"]

    started_at = time.time()
    futures_map = {}

    with ThreadPoolExecutor(max_workers=3) as pool:
        with Live(_render(tasks, started_at=started_at), refresh_per_second=4) as live:
            for task in tasks:
                if task.status == TaskStatus.PENDING:
                    task.status = TaskStatus.RUNNING

            if args.chat_only:
                futures_map[pool.submit(_task_chat, args.force)] = "chat"
            else:
                if not args.no_chat:
                    futures_map[pool.submit(_task_chat, args.force)] = "chat"
                futures_map[pool.submit(_task_embed, args.force)] = "embed"
                if not args.no_seed:
                    futures_map[pool.submit(_task_seed, args.force, False)] = "seed"

            live.update(_render(tasks, started_at=started_at))

            for future in as_completed(futures_map):
                key, status, detail = future.result()
                for task in tasks:
                    if task.key == key:
                        task.status = status
                        task.detail = detail[:240]
                        break
                live.update(_render(tasks, started_at=started_at))

    failed = [t for t in tasks if t.status == TaskStatus.FAILED]
    if failed:
        from rich.console import Console

        console = Console()
        console.print("\n[red bold]Setup finished with errors.[/red bold]")
        for task in failed:
            console.print(f"  - {task.title}: {task.detail}")
        raise SystemExit(1)

    from rich.console import Console

    console = Console()
    console.print("\n[green bold]Setup complete.[/green bold]")
    console.print("Start the stack:\n  docker compose up --build")
    console.print("Poll RAG progress:\n  curl http://localhost:8000/api/v1/rag/status")


if __name__ == "__main__":
    main()
