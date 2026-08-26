from datetime import date
from uuid import uuid4

from app.agents.context import build_messages, source_context
from app.agents.prompts import system_prompt_for
from app.controllers.chat_controller import encode_sse
from app.agents.orchestrator import AgentEvent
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


def test_mode_prompts_and_sse_encoding():
    assert "1,000 and 1,400" in system_prompt_for(ChatMode.SHIP30)
    assert "Markdown artifact" in system_prompt_for(ChatMode.ARTIFACT)
    assert "self-contained HTML" in system_prompt_for(ChatMode.ARTIFACT, html_artifact=True)

    encoded = encode_sse(AgentEvent("token", {"text": "hello"}))
    assert encoded == 'event: token\ndata: {"text": "hello"}\n\n'
