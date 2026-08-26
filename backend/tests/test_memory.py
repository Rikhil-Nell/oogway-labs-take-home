from app.agents.memory import (
    apply_memory_updates,
    extract_memory_updates,
    user_memory_context,
)
from app.models.user import User


def test_extract_name_from_introduction():
    name, notes = extract_memory_updates("hey there I am rikhil")
    assert name == "Rikhil"
    assert any("Rikhil" in note for note in notes)


def test_apply_memory_updates_display_name():
    user = User(username="remiscus", password_hash="x", display_name=None, memory_notes=[])
    changed = apply_memory_updates(user, "I am Rikhil")
    assert changed is True
    assert user.display_name == "Rikhil"
    assert user.memory_notes


def test_user_memory_context_includes_name():
    user = User(
        username="remiscus",
        password_hash="x",
        display_name="Rikhil",
        memory_notes=["Introduced as Rikhil"],
    )
    context = user_memory_context(user)
    assert "Preferred name: Rikhil" in context
    assert "Introduced as Rikhil" in context


def test_apply_memory_is_idempotent():
    user = User(
        username="remiscus",
        password_hash="x",
        display_name="Rikhil",
        memory_notes=["Introduced as Rikhil"],
    )
    assert apply_memory_updates(user, "I am Rikhil") is False
