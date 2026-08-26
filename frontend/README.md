# Frontend

React + Vite + Tailwind interface for Lenny Growth Assistant.

```bash
npm install
npm run dev
```

The Vite dev server proxies `/api` to `http://localhost:8000`. Production is
served by nginx in Compose on http://localhost:5173.

Key UI features:

- Cookie-authenticated registration/login
- Persistent conversation sidebar
- SSE streaming chat with retrieval/generation status
- Expandable transcript citation chips
- Ship 30 and artifact composer modes
- Markdown preview/source artifact panel; HTML uses a sandboxed, sanitized iframe
- React Bits `SpotlightCard` installed through the shadcn registry MCP
