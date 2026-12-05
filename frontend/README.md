# MemoryMesh Frontend

React 18 + TypeScript + Vite + Tailwind CSS client for the MemoryMesh API.
All seven workspace routes read live server data; there are no mock datasets in
the connected app.

## Setup

```bash
npm install
cp .env.example .env    # Windows: copy .env.example .env
npm run dev             # http://127.0.0.1:5173
```

`frontend/.env`:

```ini
VITE_API_BASE_URL=http://127.0.0.1:8000
VITE_API_TIMEOUT_MS=60000
```

These values are inlined at build time. Never put secrets in `VITE_*` variables.

## Scripts

| Command | Purpose |
| --- | --- |
| `npm run dev` | Vite development server |
| `npm run build` | Type-check and production build to `dist/` |
| `npm run preview` | Serve the production build on :4173 |
| `npm run typecheck` | TypeScript project build |
| `npm test` | Vitest unit/component tests |
| `npm run test:watch` | Watch mode |
| `npm run test:e2e` | Playwright browser workflows |

## Routes

`/dashboard`, `/chat`, `/memories`, `/graph`, `/timeline`, `/conflicts`,
`/settings`, plus a 404 page. Routes are lazy-loaded; heavy graph and chart code
ships in separate chunks.

## Structure

- `src/app` — router, providers, lazy boundaries.
- `src/pages` — route components.
- `src/components` — layout, chat, memories, conflicts, graph, timeline, settings,
  shared controls.
- `src/hooks` — API-backed state (workspace, memories, chat session, graph,
  timeline, conflicts, extraction, system status).
- `src/services` — single HTTP transport with timeout and consistent error
  handling, plus feature services.
- `e2e` — Playwright workflows against an isolated database.

## Behavior

- The sidebar, mobile navigation, search, filters, forms, dialogs, graph controls,
  chat, proposals and export are wired to real actions.
- Settings are read-only capability/status views except the JSON export.
- The layout reports the actual API mode: full, degraded or offline.
- No authentication exists; the workspace is shared.

## Testing

```bash
npm test
npm run build
# Browser tests need the isolated backend described in docs/testing-guide.md
npm run test:e2e
```

Full project documentation: [`../README.md`](../README.md) and
[`../docs/architecture.md`](../docs/architecture.md).
