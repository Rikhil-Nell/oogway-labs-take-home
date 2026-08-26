from app.agents.rag_agent import RetrievalPlan, _is_conversational, plan_retrieval
from app.core.config import LLMProvider
from app.schemas.session import ChatMode


def test_is_conversational_skips_memory_questions():
    assert _is_conversational("do you remember me?")
    assert _is_conversational("hey there I am rikhil")
    assert not _is_conversational("What retention tactics do PLG companies use?")


async def test_plan_heuristic_skips_chat_smalltalk(monkeypatch):
    async def _fail(*args, **kwargs):
        raise AssertionError("should not retrieve")

    monkeypatch.setattr("app.agents.rag_agent._bundled_retrieve", _fail)
    from app.agents.rag_agent import _plan_with_heuristic

    plan = await _plan_with_heuristic(
        None,  # type: ignore[arg-type]
        content="do you remember me?",
        mode=ChatMode.CHAT,
    )
    assert plan.searched is False
    assert plan.hits == []


async def test_plan_heuristic_searches_research_questions(monkeypatch):
    from datetime import date
    from uuid import uuid4

    from app.schemas.rag import ChunkHit

    hit = ChunkHit(
        chunk_id=uuid4(),
        episode_id=uuid4(),
        chunk_index=0,
        text="Retention",
        score=0.9,
        guest="Guest",
        title="Title",
        youtube_url=None,
        publish_date=date.today(),
        slug="guest",
    )

    async def _retrieve(db, query):
        return [hit]

    monkeypatch.setattr("app.agents.rag_agent._bundled_retrieve", _retrieve)
    from app.agents.rag_agent import _plan_with_heuristic

    plan = await _plan_with_heuristic(
        None,  # type: ignore[arg-type]
        content="How do guests approach retention?",
        mode=ChatMode.CHAT,
    )
    assert plan.searched is True
    assert len(plan.hits) == 1


async def test_plan_anthropic_no_search(monkeypatch):
    class FakeResponse:
        status_code = 200

        def json(self):
            return {
                "stop_reason": "end_turn",
                "content": [{"type": "text", "text": "NO_SEARCH"}],
            }

    class FakeClient:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

        async def post(self, *args, **kwargs):
            return FakeResponse()

    monkeypatch.setattr("app.agents.rag_agent.httpx.AsyncClient", lambda **kw: FakeClient())
    monkeypatch.setattr("app.core.config.settings.ANTHROPIC_API_KEY", "sk-test")

    from app.agents.rag_agent import _plan_with_anthropic_tools

    plan = await _plan_with_anthropic_tools(
        None,  # type: ignore[arg-type]
        content="hello!",
        mode=ChatMode.CHAT,
    )
    assert plan.searched is False
    assert plan.hits == []


async def test_plan_retrieval_uses_anthropic_when_configured(monkeypatch):
    async def _anthropic(db, *, content, mode):
        return RetrievalPlan(hits=[], searched=False)

    monkeypatch.setattr("app.agents.rag_agent._plan_with_anthropic_tools", _anthropic)
    monkeypatch.setattr("app.core.config.settings.ANTHROPIC_API_KEY", "sk-test")

    plan = await plan_retrieval(
        None,  # type: ignore[arg-type]
        content="hi",
        mode=ChatMode.CHAT,
        provider=LLMProvider.anthropic,
    )
    assert plan.searched is False
