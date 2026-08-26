# RAG strategy — Lenny's Podcast transcripts

> Design note for ingest + retrieval. Implementation pending.

## Corpus source

**Primary:** [ChatPRD/lennys-podcast-transcripts](https://github.com/ChatPRD/lennys-podcast-transcripts)

```text
episodes/{guest-slug}/transcript.md   # YAML frontmatter + body
index/README.md                       # topic catalog (303 episodes in current mirror)
index/{topic}.md                      # episode lists per topic (50+ files)
```

Each `transcript.md` frontmatter includes: `guest`, `title`, `youtube_url`, `publish_date`, `description`, `duration`, etc.

The `index/` folder maps **topics → episodes** (e.g. `growth-strategy.md` → 33 guests).

This repo is unusually well-suited for **scoped retrieval** — not just naive global chunking.

---

## Proposed approach: hierarchical retrieval

Naive RAG (embed all chunks, global top-k) works but wastes context and dilutes results across 303 episodes. Better:

```text
Query
  → 1. Topic / episode routing (metadata + index)
  → 2. Scoped vector search (chunks within candidates)
  → 3. Pack 3–5 chunks into Qwen @ 8192 ctx
  → Generate with citation IDs
```

### Layer 1 — Episode catalog (Postgres, no vectors)

Ingest once from frontmatter + index files:

| Table | Source |
|-------|--------|
| `episodes` | YAML frontmatter per transcript |
| `episode_topics` | Parse `index/*.md` links → topic tags |

Enables filters: guest name, topic, date, full citation metadata for chips.

### Layer 2 — Topic routing (cheap scope narrowing)

Before vector search:

1. **Keyword/topic match** — map query terms to index topics (`growth`, `retention`, `PMF`, …)
2. **Optional LLM classify** — pick 1–3 topics from `index/README.md` list (small prompt, or rules)
3. **Candidate episodes** — union of episodes from matched topic files (33 not 269)

Also support explicit filters: “What did Brian Balfour say?” → route by guest slug directly.

### Layer 3 — Chunk vectors (pgvector, scoped)

- Chunk **transcript body only** (strip frontmatter; metadata lives on `episodes`)
- ~600–900 tokens, 120 overlap
- Embed with **Jina v5** (`query` vs `document` prompts)
- Search: `WHERE episode_id IN (:candidates) ORDER BY embedding <=> :query LIMIT 8`
- Rerank / threshold → keep top **3–5 chunks** for prompt

### Layer 4 — Context budget (Qwen 3.5 9B @ 8192)

| Slot | Budget |
|------|--------|
| System + agent instructions | ~800 tokens |
| Retrieved chunks (3–5) | ~1,500–2,500 tokens |
| Recent chat (last 2–3 turns) | ~800–1,200 tokens |
| Generation headroom | rest |

**Session memory:** persist full history in Postgres; **prompt** only includes recent turns + optional rolling summary (not full thread). Fits 8 GB VRAM + 8192 ctx.

---

## What frontmatter + index buy us

| Feature | How |
|---------|-----|
| Better citations | Chips from `guest`, `title`, `youtube_url` — not parsed from chunk text |
| Scoped search | Index narrows episodes before expensive vector compare |
| Guest-specific Q&A | Route by `episodes.guest_slug` |
| Topic browsing | Surface related episodes in UI later |
| Honest “don’t know” | Empty candidate set or low similarity → no generation |

---

## Ingest pipeline (planned)

```text
1. Clone corpus → data/lennys-podcast-transcripts
2. Parse index/*.md → episode_topics
3. For each episodes/*/transcript.md:
     parse YAML → episodes row
     chunk body → transcript_chunks + embeddings
4. Record ingest version / git SHA in DB
```

Script: `backend/app/rag/ingest.py` (TBD)

---

## Open decisions

- [ ] Topic routing: rules-first vs small LLM call
- [ ] Episode-level embeddings (title+description) as stage-1 before chunk search?
- [ ] Minimum similarity threshold for “not in corpus”
- [ ] Lenny official starter pack vs full ChatPRD mirror (269 vs 50) — ChatPRD recommended for take-home
