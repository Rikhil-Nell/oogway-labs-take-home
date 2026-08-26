"""Lightweight cross-session user memory (name + notes)."""

from __future__ import annotations

import re

from app.models.user import User

_MAX_NOTES = 20
_NAME_PATTERN = re.compile(
    r"(?:^|\b)(?:i am|i'm|my name is|call me|this is)\s+([A-Za-z][A-Za-z0-9\s'-]{0,48})\b",
    re.IGNORECASE,
)
_ROLE_PATTERN = re.compile(
    r"(?:^|\b)(?:i am a|i'm a|i work as a?|my role is)\s+([^.!?\n]{3,80})",
    re.IGNORECASE,
)
_COMPANY_PATTERN = re.compile(
    r"(?:^|\b)(?:i work at|i'm at|my company is)\s+([^.!?\n]{2,80})",
    re.IGNORECASE,
)


def _clean_name(raw: str) -> str:
    name = raw.strip().strip(".,!?")
    # Drop trailing clause: "Rikhil and I build..." -> "Rikhil"
    name = re.split(r"\s+(?:and|from|at|who)\s+", name, maxsplit=1, flags=re.IGNORECASE)[0]
    return name.strip().title()[:100]


def _append_note(notes: list[str], note: str) -> list[str]:
    normalized = note.strip()
    if not normalized:
        return notes
    if any(existing.lower() == normalized.lower() for existing in notes):
        return notes
    updated = [*notes, normalized]
    return updated[-_MAX_NOTES:]


def extract_memory_updates(content: str) -> tuple[str | None, list[str]]:
    """Parse self-introductions and stable facts from a user message."""
    display_name: str | None = None
    notes: list[str] = []

    name_match = _NAME_PATTERN.search(content)
    if name_match:
        display_name = _clean_name(name_match.group(1))
        if display_name:
            notes = _append_note(notes, f"Introduced as {display_name}")

    role_match = _ROLE_PATTERN.search(content)
    if role_match:
        notes = _append_note(notes, f"Role: {role_match.group(1).strip()}")

    company_match = _COMPANY_PATTERN.search(content)
    if company_match:
        notes = _append_note(notes, f"Company: {company_match.group(1).strip()}")

    return display_name, notes


def apply_memory_updates(user: User, content: str) -> bool:
    """Merge parsed facts into the user row. Returns True if anything changed."""
    display_name, notes = extract_memory_updates(content)
    changed = False

    if display_name and display_name.lower() not in {"a", "an", "the"}:
        if display_name.lower() != user.username.lower():
            if not user.display_name or user.display_name.lower() != display_name.lower():
                user.display_name = display_name
                changed = True

    existing = list(user.memory_notes or [])
    for note in notes:
        updated = _append_note(existing, note)
        if updated != existing:
            existing = updated
            changed = True
    if existing != (user.memory_notes or []):
        user.memory_notes = existing
        changed = True

    return changed


def user_memory_context(user: User) -> str:
    """Prompt block injected into the system message."""
    lines: list[str] = []
    if user.display_name:
        lines.append(f"Preferred name: {user.display_name}")
    if user.username:
        lines.append(f"Account username: {user.username}")

    notes = user.memory_notes or []
    if notes:
        lines.append("Notes remembered from prior chats:")
        lines.extend(f"- {note}" for note in notes[-10:])

    if not lines:
        return ""
    return "USER MEMORY (persists across sessions for this account):\n" + "\n".join(lines)
