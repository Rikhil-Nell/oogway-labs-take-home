from datetime import date
from uuid import uuid4

from app.agents.context import build_messages, source_context
from app.agents.prompts import (
    history_limit_for_mode,
    max_tokens_for_mode,
    system_prompt_for,
)
from app.agents.orchestrator import _artifact_format, _artifact_title
from app.controllers.chat_controller import encode_sse
from app.agents.orchestrator import AgentEvent
from app.schemas.artifact import ArtifactFormat
from app.schemas.rag import ChunkHit
from app.schemas.session import ChatMode


def _hit() -> ChunkHit:
    return ChunkHit(
        chunk_id=uuid4(),
        episode_id=uuid4(),
        chunk_index=3,
        text="Retention improves when teams shorten time to first value.",
        score=0.82,
        guest="Example Guest",
        title="Building durable retention",
        youtube_url="https://youtube.com/watch?v=example",
        publish_date=date(2025, 1, 2),
        slug="example-guest",
    )


def test_context_includes_numbered_sources():
    hit = _hit()
    context = source_context([hit])
    assert "[1] Example Guest" in context
    assert hit.text in context

    messages = build_messages([], "How should I improve retention?", [hit])
    assert messages[-1]["role"] == "user"
    assert "SOURCES:" in messages[-1]["content"]

    casual = build_messages([], "do you remember me?", [])
    assert "SOURCES:" not in casual[-1]["content"]


def test_mode_prompts_and_sse_encoding():
    chat_prompt = system_prompt_for(ChatMode.CHAT)
    assert "USER MEMORY" in chat_prompt
    assert "do not claim amnesia" in chat_prompt.lower()

    ship30 = system_prompt_for(ChatMode.SHIP30)
    assert "1,000" in ship30 and "1,400" in ship30
    assert "## Hook" in ship30
    assert "Example opening" in ship30

    markdown_artifact = system_prompt_for(ChatMode.ARTIFACT)
    assert "# Title" in markdown_artifact
    assert "no preamble" in markdown_artifact.lower()

    html_prompt = system_prompt_for(ChatMode.ARTIFACT, html_artifact=True)
    assert "Tailwind utility classes" in html_prompt
    assert "HTML fragment" in html_prompt

    assert max_tokens_for_mode(ChatMode.CHAT) < max_tokens_for_mode(ChatMode.SHIP30)
    assert history_limit_for_mode(ChatMode.SHIP30) <= history_limit_for_mode(ChatMode.CHAT)

    encoded = encode_sse(AgentEvent("token", {"text": "hello"}))
    assert encoded == 'event: token\ndata: {"text": "hello"}\n\n'


def test_artifact_title_and_format_detection():
    assert _artifact_format(ChatMode.CHAT, "anything") == ArtifactFormat.MARKDOWN
    assert _artifact_format(ChatMode.ARTIFACT, "Build a checklist") == ArtifactFormat.HTML
    assert _artifact_format(ChatMode.ARTIFACT, "comparison table for PLG") == ArtifactFormat.HTML
    assert _artifact_format(ChatMode.ARTIFACT, "markdown checklist only") == ArtifactFormat.MARKDOWN

    title = _artifact_title("# Retention playbook\n\nBody", "ignored", ArtifactFormat.MARKDOWN)
    assert title == "Retention playbook"

    html_title = _artifact_title(
        '<section><h1 class="text-3xl">Growth brief</h1></section>',
        "fallback",
        ArtifactFormat.HTML,
    )
    assert html_title == "Growth brief"


def test_encode_sse_rejects_nan_scores():
    import json
    import math

    payload = encode_sse(AgentEvent("citation", {"score": float("nan"), "guest": "A"}))
    data_line = next(line for line in payload.splitlines() if line.startswith("data:"))
    parsed = json.loads(data_line.removeprefix("data:"))
    assert parsed["score"] == 0.0
    assert math.isfinite(parsed["score"])


    from app.agents.llm import _anthropic_stream_token

    token = _anthropic_stream_token(
        {
            "type": "content_block_delta",
            "delta": {"type": "text_delta", "text": "Hello"},
        }
    )
    assert token == "Hello"
    assert _anthropic_stream_token({"type": "message_start"}) is None
