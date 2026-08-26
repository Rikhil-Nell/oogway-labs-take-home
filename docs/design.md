# Design — Lenny Growth Assistant

> UI/UX principles and interaction design. Functional requirements live in [PRD.md](./PRD.md).

## 1. Design goals

- **Feel like Claude** — familiar chat + artifact split; minimal learning curve for product teams
- **Snappy** — instant session switches, responsive input, streaming answers; SolidJS for fine-grained reactivity without virtual DOM overhead
- **Trust-first** — citations visible but unobtrusive; grounding beats polish
- **Department-versatile** — same layout serves research (Growth PM) and content (Product Marketer) workflows

---

## 2. Information architecture

```text
App
├── Sidebar (collapsible)
│   ├── New chat
│   └── Session list (title + timestamp)
├── Main chat column
│   ├── Message thread
│   ├── Citation chips (per assistant message)
│   └── Composer (text + skill shortcuts)
└── Artifact panel (optional, right)
    ├── Tabs: Preview | Source
    └── Rendered Markdown or sandboxed HTML
```

**Header (minimal):** app name, active LLM provider badge (Ollama / Anthropic), settings link.

---

## 3. Key screens & states

### Empty state
- Welcome copy tailored to product/growth research
- Suggested prompts (e.g. "How do Lenny guests approach retention?", "Draft a Ship 30 essay on onboarding")

### Chat — user message
- Right-aligned or neutral bubble; timestamp optional

### Chat — assistant message
- Left-aligned; supports streaming text
- **Citation chips** — small pill(s) at bottom or inline end of message
  - Collapsed: source label (e.g. guest name or episode short title)
  - Expanded (click): excerpt, episode metadata, link if available

### Loading / retrieval
- Typing indicator or "Searching transcripts…" before first token
- Distinguish retrieval vs generation in debug/logs; UI shows single cohesive loading state

### Error states
- Ollama unavailable → banner + retry; suggest checking `OLLAMA_*` env
- Empty retrieval → assistant explains corpus gap honestly
- DB down → health banner; chat disabled

### Ship 30 skill
- Trigger: composer chip/button "Ship 30 essay" or agent-routed natural language
- Output: long-form message in thread; optional "Open as artifact" for editing/viewing

### Artifact panel
- Opens on artifact creation; resizable or 50/50 split with chat
- **Markdown:** rendered with typography plugin
- **HTML:** sandboxed iframe or sanitized DOM; no raw HTML in chat body
- Close/minimize without losing session

---

## 4. Interaction patterns

| Action | Behavior |
|--------|----------|
| New chat | `POST /sessions` → clear thread, focus composer |
| Select past session | Load messages; artifact panel clears unless re-opened |
| Send message | Optimistic user bubble; stream assistant response |
| Click citation chip | Toggle expanded source detail inline or popover |
| Toggle LLM | Settings drawer; shows current provider; requires reload or next message |
| Generate artifact | Panel slides in; chat remains interactive |

---

## 5. Visual direction

- **Layout:** Claude-inspired — light neutral background, readable serif/sans pairing optional
- **Density:** Comfortable for long-form Ship 30 output; skimmable headings in artifacts
- **Citation chips:** Subtle border, muted fill; expand with clear hierarchy (title → excerpt)
- **Artifact panel:** Slightly elevated surface (card) to separate from chat

Exact color tokens TBD during frontend implementation; prioritize contrast and accessibility.

---

## 6. Responsive behavior

| Breakpoint | Layout |
|------------|--------|
| Desktop (≥1024px) | Sidebar + chat + artifact panel (three-column) |
| Tablet (768–1023px) | Sidebar collapsible; artifact as overlay/drawer |
| Mobile (<768px) | Single column; artifact full-screen modal |

Primary target: **desktop** (internal tool). Mobile is best-effort, not v1 priority.

---

## 7. Accessibility

- Keyboard: composer focus on load; Enter to send, Shift+Enter newline
- Focus trap in artifact modal on mobile
- Citation chips: button semantics, `aria-expanded`
- Streaming regions: `aria-live="polite"` on assistant message container
- Color contrast WCAG AA for text and chips

---

## 8. Frontend stack (planned)

| Choice | Rationale |
|--------|-----------|
| **SolidJS** | Fine-grained reactivity; snappy updates during streaming chat |
| **Vite** | Fast dev server; aligns with backend local workflow |
| **Tailwind CSS** | Utility-first; rapid Claude-like layout |
| **Solid Router** | Session routes optional (`/chat/:sessionId`) |

Component scope: chat thread, composer, citation chip, artifact viewer, sidebar, settings drawer, provider badge.

---

## 9. Design decisions log

| Decision | Alternative considered | Why |
|----------|---------------------|-----|
| Citation chips vs footnotes | Inline `[1]` links | Chips keep chat clean; detail on demand |
| SolidJS vs React | React (larger ecosystem) | Snappiness for streaming; author familiarity |
| Artifact panel vs inline only | Markdown in chat bubble | Brief requires Claude Artifacts-style viewer |
| Anonymous sessions | Login | Local eval reproducibility |

---

## 10. Out of scope (design)

- User profile / avatar
- Dark mode (nice-to-have, not v1)
- Drag-and-drop file upload
- Real-time collaboration
