# PRD — Lenny Growth Assistant

## 1. Executive summary

**Lenny Growth Assistant** is an internal AI tool that turns Lenny's Podcast transcripts into a trustworthy research and content workspace for product-side teams. Users ask product and growth questions, receive **grounded answers with citations**, generate **Ship 30 for 30-style essays**, and produce **Markdown or HTML artifacts** rendered in-app — without managing prompts, models, or infrastructure.

This is a forward-deployment engagement: optimized for a evaluator who can clone, run, test, and extend the system locally in under 10 minutes.

---

## 2. Discovery brief

### Primary users

The tool serves the **product-side department** broadly — anyone doing research or content work tied to product and growth:

| Persona | Primary job |
|---------|-------------|
| **Growth PM** | Research tactics, frameworks, and experiments; validate ideas against what Lenny's guests have actually said |
| **Product Marketer** | Turn podcast insights into publishable content (essays, posts, internal briefs) |

Both personas share the same core need: **grounded knowledge from Lenny's corpus**, fast, with outputs they can reuse and share.

**Secondary users:** founders/operators on small teams, content leads, and client engineers evaluating or extending the deployment.

**Not optimizing for v1:** external customers, multi-tenant SaaS admins, or engineers configuring AI pipelines.

### Problem

Lenny's Podcast is a rich knowledge base (100+ episodes, world-class PM/growth guests), but:

- Full episodes are long; manual search across transcripts is slow
- Generic LLM chat hallucinates or gives advice disconnected from guest context
- Turning insights into formatted content (essays, frameworks, checklists) requires copy-paste across tools
- Teams shouldn't need to understand RAG, model APIs, or prompt engineering to get value

### Pain removed

| Today | With the assistant |
|-------|-------------------|
| Hours searching transcripts | RAG retrieval + cited answers in seconds |
| Untrusted generic AI advice | Strict grounding; "not in corpus" when unsupported |
| Context lost between tools | Chat + artifact viewer in one product |
| Manual essay formatting | Ship 30 skill with encoded writing rules |
| Model/prompt complexity | Config-driven LLM toggle; llama.cpp/Qwen default |

### Success metrics

**Product:** ≥80% of evaluator test questions receive an answer with ≥1 valid transcript citation, *or* an explicit statement that the corpus does not support an answer (no fabricated guest quotes).

**Operational:** Fresh clone → documented setup → first grounded chat response in **< 10 minutes** without author contact.

**Secondary (Ship 30):** Essay output within 1,000–1,400 words with required structure (hook, headings, bullets, bold, takeaway).

---

## 3. Assumptions

| Assumption | Rationale |
|------------|-----------|
| Single-tenant **local demo** | Assignment evaluates via clone-and-run, not cloud deploy |
| **Username/password auth** | JWT httpOnly cookies keep local evaluator sessions persistent |
| **llama.cpp is demo default** | Qwen 3.5 9B runs locally (assignment mentions Ollama; llama.cpp chosen for OpenAI-compatible Docker GPU serving) |
| Transcripts **pre-ingested** via script or startup job | Evaluator should not scrape the web at runtime |
| Users trust **citations over fluency** | Prefer honest gaps over confident hallucination |
| **Custom agent orchestrator** | FastAPI-owned loop with mode routing (chat / Ship 30 / artifact), agentic RAG tools, and dual LLM adapters — not the Claude Agent SDK subprocess |
| Citations shown as **compact UI chips** | Expand on click for full source detail — keeps chat scannable |
| Product-side department is primary audience | Versatile tool; research and content workflows equally supported |

---

## 4. Scope

### Included (v1)

- FastAPI backend, PostgreSQL persistence, session-based chat
- RAG over Lenny transcript corpus with source traceability
- Grounded conversational assistant (follow-ups, session context)
- Ship 30 for 30 content skill (~1,250 words, structured format)
- Artifact generation (Markdown / HTML) + in-app viewer with HTML sanitization
- Username/password auth (JWT httpOnly cookies, refresh rotation)
- LLM config: llama.cpp/Qwen (demo) + Anthropic Messages API (cloud toggle)
- Docker Compose one-command startup, `.env.example`, structured logs
- Automated tests on critical API paths + manual UI test plan
- Agent transcripts folder

### Excluded (intentional)

| Excluded | Why |
|----------|-----|
| Google OAuth / SSO | Not in brief; username/password keeps local demo simple |
| Supabase / Railway | Local Postgres + Compose is more reproducible |
| Live transcript scraping / refresh | Out of scope for take-home |
| Multi-tenant admin, billing, RBAC | Internal demo, not SaaS |
| Production cloud deploy | Handoff is local operation |
| Collaborative artifact editing | View-only v1 sufficient |

---

## 5. User flows

### Flow 1 — Grounded Q&A

1. User opens app → starts new chat (new session UUID)
2. Asks a product/growth question (e.g. "How do guests talk about activation metrics?")
3. Assistant retrieves relevant transcript chunks, answers with **citation chip(s)** at bottom or beside the answer
4. User clicks citation chip → expanded source detail (episode, guest, excerpt/link)
5. User asks follow-up → same session context preserved

### Flow 2 — Ship 30 essay

1. User has chat context (optional) or provides a topic
2. Invokes **Ship 30 skill** (explicit action or natural-language trigger routed by agent)
3. Assistant produces ~1,250-word essay: hook, narrative, headings, bullets, selective bold, grounded takeaway
4. Claims cite transcript sources; output visible in chat and optionally as artifact

### Flow 3 — Artifact generation

1. User requests a deliverable (checklist, framework, one-pager) from current conversation
2. Agent generates Markdown or complete HTML/CSS snippet
3. **Artifact panel** opens beside chat (Claude Artifacts-style)
4. Markdown renders natively; HTML renders in sandboxed/sanitized viewer

---

## 6. Functional requirements

Mapped to assignment sections:

| # | Requirement | Acceptance hint |
|---|-------------|-----------------|
| 3.1 | FastAPI, sessions, PostgreSQL | New chat, isolated context, persisted messages |
| 3.1 | Agent layer | Orchestrator routes chat / Ship 30 / artifacts; agentic RAG when needed |
| 3.1 | API quality | Validation, structured errors, `/health`, `/health/db` |
| 3.2 | LLM toggle | llama.cpp default; cloud optional; visible in UI/config |
| 3.3 | Knowledge base | Ingest, chunk, index, cite sources |
| 4.1 | Grounded chat | RAG, follow-ups, honest "don't know" |
| 4.2 | Ship 30 skill | Dedicated skill with encoded writing principles |
| 4.3 | Artifact viewer | In-panel render; sanitized HTML |
| 5 | Operability | Compose, `.env.example`, logs, graceful degradation |

---

## 7. Acceptance criteria / evaluator test script

### Setup
- [ ] Clone repo, `cp .env.example .env`, `docker compose up --build`
- [ ] `/health` and `/health/db` return healthy

### Chat & grounding
- [ ] Create new session; messages persist after refresh
- [ ] Ask PM/growth question → answer includes citation chip(s) or explicit "not covered"
- [ ] Follow-up uses prior context
- [ ] Stop llama.cpp → clear error, app does not crash

### Ship 30
- [ ] Invoke skill → ~1,250 word structured essay
- [ ] Output includes hook, headings, bullets, bold, takeaway
- [ ] Claims grounded in corpus

### Artifacts
- [ ] Request framework/checklist → renders in side panel
- [ ] HTML artifacts sandboxed; `architecture.md` documents allow/deny policy

### Documentation
- [ ] README runbook complete
- [ ] PRD, design.md, architecture.md present
- [ ] Agent transcripts included (secrets redacted)

---

## 8. Risks & trade-offs

| Risk | Mitigation |
|------|------------|
| **Hallucination** | RAG + citation requirement; agent instructed to refuse unsupported claims |
| **Local model quality** | Qwen model runs through llama.cpp; cloud fallback documented |
| **Latency** | Retrieval + local inference may be slow; streaming responses in UI |
| **HTML XSS in artifacts** | Sanitize / iframe sandbox; document permitted tags |
| **Ingestion freshness** | v1: static ingest at deploy; no live scrape |
| **Agent SDK vs custom stack** | Custom orchestrator chosen for dual-provider SSE streaming, Docker reproducibility, and explicit mode/skill boundaries without a Claude Code subprocess |

---

## 9. Implementation plan

| Phase | Deliverable | Status |
|-------|-------------|--------|
| 1 | Backend scaffold, DB, sessions, Compose | Done |
| 2 | Transcript ingestion + RAG + citations | Complete |
| 3 | Agent orchestrator (chat, Ship 30, artifacts, agentic RAG) | Complete |
| 4 | React frontend (chat + artifact panel) | Complete |
| 5 | llama.cpp local + Claude provider toggle | Complete |
| 6 | Tests, agent transcripts, demo video | In progress |

---

## 10. Open items (TBD)

- **Seed distribution** — publish the generated pg_dump tarball to HuggingFace
- **Ingestion strategy** — startup job vs explicit `ingest` script (decide after corpus review)
- **Citation chip detail** — exact expanded view content (episode title, guest, excerpt)
