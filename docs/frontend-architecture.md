# Phase 2 — Frontend Architecture

Phase 2 delivers a complete, interactive frontend for MemoryMesh using mock data. No backend, database, AI model or authentication is connected. Every visible number comes from one shared demo dataset, so the interface behaves like the real product while remaining fully local.

- App root: [`frontend/`](../frontend)
- Phase 1 architecture: [`02-architecture.md`](02-architecture.md)
- API contract the frontend is typed against: [`04-api-spec.md`](04-api-spec.md)

---

## 1. Stack

| Concern | Choice |
| --- | --- |
| UI | React 18 + TypeScript + Vite |
| Styling | Tailwind CSS 3 + CSS custom properties |
| Routing | React Router DOM 7 (`createBrowserRouter`) |
| Icons | Lucide React |
| Charts | Recharts |
| Graph | `@xyflow/react` (React Flow 12) |
| Dates | date-fns |
| Validation | Zod (memory form) |
| State | `useState` / `useSyncExternalStore` / one Toast context |

No Redux, no TanStack Query in this phase: server state does not exist yet, and the mock store already provides a single source of truth.

## 2. Folder structure

```
frontend/
├─ public/                      favicon, logo, empty-state illustration
├─ src/
│  ├─ app/                      App, router, providers
│  ├─ components/
│  │  ├─ common/                Button, IconButton, Badge, Modal, ConfirmDialog,
│  │  │                         SearchInput, Select, Dropdown, Tooltip, Tabs,
│  │  │                         EmptyState, LoadingState, ErrorState, PageHeader,
│  │  │                         StatCard, Toast, Toggle
│  │  ├─ layout/                AppLayout, Sidebar, Header, MobileNavigation,
│  │  │                         PageContainer, Breadcrumbs
│  │  ├─ dashboard/             MemoryStats, ActivityChart, CategoryChart,
│  │  │                         StatusChart, RecentActivity, RecentMemories,
│  │  │                         QuickActions
│  │  ├─ chat/                  ChatWindow, ChatMessage, ChatInput, ChatSidebar,
│  │  │                         ExtractionPreview, MemoryUpdateCard,
│  │  │                         TypingIndicator
│  │  ├─ memories/              MemoryTable, MemoryCard, MemoryFilters,
│  │  │                         MemoryDetailPanel, MemoryForm, MemoryHistory,
│  │  │                         MemoryStatusBadge
│  │  ├─ graph/                 MemoryGraphCanvas, EntityNode, MemoryNode,
│  │  │                         ConflictNode, GraphToolbar, GraphLegend,
│  │  │                         GraphDetailsPanel
│  │  ├─ timeline/              TimelineItem, TimelineList, TimelineFilters
│  │  ├─ conflicts/             ConflictCard, ConflictComparison,
│  │  │                         ConflictFilters (tabs live in the page), 
│  │  │                         ConflictResolutionPanel
│  │  └─ settings/              GeneralSettings, MemorySettings,
│  │                            DisplaySettings, DataSettings, SettingsCard
│  ├─ data/                     mockMemories, mockRelations, mockConflicts,
│  │                            mockEvents, mockMessages, mockAnalytics
│  ├─ hooks/                    useDatabase, useMemories, useChat, useGraph,
│  │                            useTimeline, useConflicts
│  ├─ pages/                    Dashboard, Chat, Memories, Graph, Timeline,
│  │                            Conflicts, Settings, NotFound
│  ├─ services/                 api, mockStore, memoryService, chatService,
│  │                            graphService, conflictService
│  ├─ styles/                   globals.css, design-tokens.css
│  ├─ types/                    memory, relation, conflict, event, message,
│  │                            analytics, api
│  └─ utils/                    dateUtils, formatters, memoryUtils,
│                               graphUtils, searchUtils
├─ .env.example
├─ index.html
├─ tailwind.config.js
├─ postcss.config.js
├─ tsconfig*.json
└─ vite.config.ts
```

Files added beyond the Phase 2 brief, each with a clear job:

| File | Why |
| --- | --- |
| `services/mockStore.ts` | One mutable dataset + subscriptions. Without it, pages would drift apart, violating the data-consistency rule. |
| `hooks/useDatabase.ts` | Subscribes components to that store and simulates an initial load. |
| `components/common/Toggle.tsx` | Accessible switch reused by all settings sections. |
| `components/common/Toast.tsx` | Required feedback after conflict resolution, edits and deletions. |
| `components/settings/SettingsCard.tsx` | Shared frame for the four settings sections. |
| `src/vite-env.d.ts` | Vite client types (CSS and `import.meta.env`). |

`components/common/PageHeader.tsx`, `StatCard.tsx` etc. follow the brief exactly.

## 3. Routing

| Route | Page | Notes |
| --- | --- | --- |
| `/` | → `/dashboard` | `Navigate replace` |
| `/dashboard` | Dashboard | KPIs, charts, activity, quick actions |
| `/chat` | AI Memory Assistant | scripted conversation, extraction preview |
| `/memories` | Memory Explorer | table/cards, filters, detail drawer, CRUD |
| `/graph` | Memory Graph | React Flow canvas, legend, details |
| `/timeline` | Memory Timeline | grouped audit trail with filters |
| `/conflicts` | Memory Conflicts | queue, comparison, resolution |
| `/settings` | Settings | four settings tabs |
| `*` | NotFound | rendered inside the shared shell |

All routes share `AppLayout` (sidebar + header + footer). Vite's dev server and preview serve the SPA fallback, so refreshing any route preserves it.

## 4. Data flow

```
data/*.ts  →  services/mockStore.ts  →  services/*Service.ts  →  hooks/*  →  pages/components
                     ▲                                                    │
                     └──────────── mutations (create, edit, delete, resolve)┘
```

- `mockStore` holds `memories`, `relations`, `conflicts`, `events`, `messages`, `conversation`.
- Every mutation replaces the state object, then notifies subscribers; `useSyncExternalStore` re-renders only the consuming components, so a change on one page is immediately visible on every other page.
- Dashboard counters and distributions are derived from the store (`getAnalyticsSync`), never hardcoded, so stats always agree with the explorer and conflicts page.
- Mock services are `async` with small artificial latencies; this preserves the loading/error states Phase 3 needs.

### Drag/selection integrity in the graph
Graph nodes are laid out deterministically (`utils/graphUtils.ts`): entities on the left, then current, historical and disputed/archived columns. React Flow owns node positions after mount, so dragging a node does not reset when another node is selected.

## 5. Interface contract for Phase 3

Each service mirrors an endpoint from [`04-api-spec.md`](04-api-spec.md):

| Service | Functions | Phase 3 endpoint |
| --- | --- | --- |
| `memoryService` | `getMemories`, `getMemoryById`, `createMemory`, `updateMemory`, `deleteMemory`, `getMemoryHistory`, `getAnalytics` | `/memories`, `/memories/{id}`, `/stats` |
| `chatService` | `sendMessage`, `getConversationHistory`, `getConversation` | `/ingest`, `/sessions/{id}/messages` |
| `graphService` | `getMemoryGraph` | `/graph` |
| `conflictService` | `getConflicts`, `resolveConflict` | `/conflicts`, `/conflicts/{id}/resolve` |

`services/api.ts` provides the transport seam: `mockRequest` for Phase 2, and a ready `http()` wrapper with error normalisation. Switching `VITE_DATA_SOURCE` to `http` is the intended Phase 3 flip; only the function bodies change, not their signatures.

Types are hand-written to match the Pydantic schemas. Field names follow the API contract (`subject`, `attribute`, `value`, `valid_from`…) rather than raw Mongo documents.

## 6. Design system

Tokens live in `src/styles/design-tokens.css` and are exposed to Tailwind as `canvas`, `sidebar`, `card`, `surface`, `raised`, `line`, `ink`, `muted`, `faint`, `accent`, plus semantic `success`, `warning`, `danger`, `info`, `violet` colours.

- Surfaces are opaque; elevation is a 1 px border plus a very small shadow. No `backdrop-filter`, gradients or glow.
- Inter for UI, JetBrains Mono for IDs, scores and timestamps; `tabular-nums` on metrics.
- Status colours: current = green, historical = muted, disputed = amber, archived = faint.
- Action colours: REPLACE amber, MODIFY blue, COEXIST teal, REJECT red — used in badges, not as page backgrounds.
- Focus visible everywhere (`:focus-visible` outline, form focus rings).
- Motion is limited to 150–180 ms fades/slides for dialogs, drawers and toasts.

## 7. Intentional deviations from the Phase 1 document

| Topic | Phase 1 | Phase 2 | Why |
| --- | --- | --- | --- |
| App location | `frontend/` | `frontend/` | Unchanged; the brief's `memorymesh/` tree was read as the app root. |
| Server state | TanStack Query | Hooks over a mock store | No HTTP layer exists yet; adding a query client would be unused abstraction. Phase 3 can add it behind the same services. |
| Memory status vocabulary | `active`, `superseded`, `historical`, `rejected`, `pending` | `current`, `historical`, `disputed`, `archived` | The Phase 2 brief fixes these four display statuses. `current` maps to `active`, `disputed` to `pending`/`superseded-in-review`, `archived` to `rejected`. A single mapping table (`utils/memoryUtils.ts` → `STATUS_META`) is the only place to change when the API arrives. |
| Conflict actions | REPLACE / MODIFY / COEXIST / REJECT/NOOP | Same four plus a reviewer "Mark disputed" state | "Mark disputed" is a review status, modelled as `ConflictDecision = … | "DISPUTE"`, not a fifth resolution action. |
| Graph edges | `supersedes`, `conflicts_with`, … | `SUPERSEDES`, `CONTRADICTS`, `UPDATES`, `DERIVED_FROM`, `RELATED_TO` | Brief-mandated enum, mapped 1:1 to the Phase 1 relation types in `services/graphService.ts`. |

## 8. Deferred by design

- Real HTTP calls, auth, persistence across refresh, SSE/WebSocket updates.
- Light theme, notification centre, keyboard command palette beyond ⌘K search focus.
- File import/export and bulk delete (explicitly disabled with an explanation).
- Route-level code splitting: the production bundle is ~1.1 MB before gzip (~320 kB gzipped). Splitting the graph and chart pages is the first optimisation for Phase 3.
- Component/unit tests: Phase 2 verification is typecheck + production build + manual browser checks. Automated suites belong with the backend contract in Phase 3+.

## 9. Accessibility notes

- Skip-free single `<main id="main-content">`; each icon-only control carries `aria-label`.
- Modals and the detail drawer close on `Escape`, lock background scroll, trap Tab, and restore focus on close.
- Tabs use `role="tablist"`/`aria-selected`; toggles use `role="switch"`/`aria-checked`; filters expose `aria-pressed`.
- Forms use explicit labels, inline validation messages and `aria-invalid`.
- Charts are decorative summaries; every value they show is also present as text in the surrounding UI.

---

## 10. Phase 3 — backend integration

Phase 3 keeps the Phase 2 components, design system and routes. Only the data
layer changed: the mock store became an API-backed cache.

### 10.1 What changed

| Area | Phase 2 | Phase 3 |
| --- | --- | --- |
| Transport | `mockRequest` / in-memory store | `fetch` in `services/api.ts`, base URL from `VITE_API_BASE_URL` |
| Snapshot | `data/mock*.ts` seed | `workspaceService.loadWorkspace()` fetches memories, relations, conflicts, events and analytics in parallel |
| Memory list | client filter/sort over the mock array | server-side search, category/status/source/date filters and sorting via `GET /api/memories` |
| Mutations | local array edits | `POST/PUT/DELETE /api/memories`, then one workspace refresh |
| Conflicts | local resolution logic | `PATCH /api/conflicts/{id}`; backend applies memory/history/event changes |
| Graph | client projection from the store | `GET /api/graph` (nodes, edges and positions computed by the backend) |
| Timeline | local events array | `GET /api/events?limit=200` in the workspace snapshot |
| Analytics | counters derived in the browser | `GET /api/analytics/dashboard` (snake_case mapped in `workspaceService`) |
| Chat | scripted replies + fake extraction previews | scripted replies labelled **simulated**, no extraction claims; live counts from the API |
| Delete | record removed from the array | archive (soft delete) with copy updated to "Archive" |

Files added: `services/store.ts` (API cache), `services/workspaceService.ts`
(loader + analytics mapping). Removed: `services/mockStore.ts` and the whole
`src/data/` mock dataset. `services/api.ts` keeps `ApiRequestError` and
`toErrorMessage`, which the hooks use for network/validation messages.

### 10.2 Data flow

```
FastAPI ──► api.ts ──► workspaceService ──► store.ts ──► useSyncExternalStore ──► pages
                                   ▲
       mutations (create/edit/archive/resolve) ── refresh the snapshot
```

`useMemories` still owns filter UI state, but sends the filters to the backend
and debounces typing (250 ms). The full workspace snapshot is kept for lookups
(detail drawer, related memories, sidebar counts) so pages cannot disagree.

### 10.3 Error, loading and empty states

- `useDatabase()` exposes `error`, `isLoading` and `reload()`. `AppLayout` renders
  a retry banner with the API message when the backend is unreachable.
- The Explorer surfaces mutation/validation errors above the table.
- Skeleton states appear until the first snapshot arrives; empty results keep the
  Phase 2 empty-state components.
- `ApiRequestError` maps the backend `{ error: { code, message } }` envelope, so
  messages such as `Memory 'mem_x' was not found` reach the UI unchanged.

### 10.4 Honest chat

Phase 3 explicitly does not pretend extraction exists. Scripted replies begin
with "Simulated response — no language model or extraction pipeline is connected
in Phase 3", the page carries a "Simulated assistant · AI extraction not
implemented" badge, the extraction/memory-update panels explain the omission,
and an **Add memory** action links to the Explorer form (`/memories?new=1`),
which persists through the API.

### 10.5 Graph rendering note

React Flow 12 keeps node measurements internally. The Phase 3 dataset made the
canvas remount with new nodes, which exposed two constraints:

1. nodes must declare an initial size, otherwise React Flow renders them with
   `visibility: hidden` until its measurement pass;
2. the canvas must not write nodes back after mount, because that discards
   measurements and hides the canvas.

`toNodes()` now supplies `initialWidth`/`initialHeight`, `measured` and handle
geometry, the node-sync effect was removed, and `MemoryGraphCanvas` remounts
(`key`) only when the graph payload changes. Selection is owned by React Flow.
Verified: 34 nodes visible, 53 edges rendered with relation labels.

---

## 11. Phase 4 — extraction and candidate review

The chat page now talks to the extraction API. The conversation itself stays
local, but every fact shown comes from the backend.

### 11.1 Flow

```
ChatInput
  │ user message appended to the local conversation
  ▼
POST /api/extraction/process
  │ candidates validated and stored as pending_review
  ▼
ExtractionPreview ──► MemoryCandidateCard (editable)
  │ approve                         │ reject (two-step confirmation)
  ▼                                 ▼
POST /api/candidates/{id}/approve   POST /api/candidates/{id}/reject
  │ memory + history + event +      │ candidate kept for audit
  │ memory_sources provenance       ▼
  ▼                              rejected card
refreshWorkspace() → Explorer, dashboard, timeline, graph
```

The assistant reply is built from `ExtractionResponse` (count, method,
fallback); it never claims a memory was saved before the API returns.

### 11.2 Files

| File | Role |
| --- | --- |
| `types/candidate.ts` | candidate, temporal, extraction response/status types |
| `services/extractionService.ts` | process, status, approve, reject, list |
| `hooks/useExtraction.ts` | extraction turn state, reviewer edits, review calls |
| `useExtractionStatus` (same module) | read-only provider status for Settings |
| `components/chat/MemoryCandidateCard.tsx` | editable candidate with approve/reject |
| `components/chat/ExtractionPreview.tsx` | processing, warnings, no-facts, error and review states |
| `pages/ChatPage.tsx` | orchestration and success notifications |
| `components/chat/ChatSidebar.tsx` | engine status and pipeline explanation |

### 11.3 States

- **Processing** — spinner while `/process` runs (also disables the composer).
- **Review** — one card per candidate with subject, attribute, value, category,
  confidence, source text and temporal wording; all fields except source are
  editable before approval.
- **Fallback** — warning when Ollama is unavailable and rules were used.
- **No facts** — explicit empty state with the backend message and examples.
- **Validation/API error** — error panel; approval reports the backend code.
- **Approved** — only after the response arrives; shows the memory id, toast, and
  refreshed workspace.
- **Rejected** — confirmation first, then a card marked rejected and kept for
  audit; no memory is created.

### 11.4 Category additions

The frontend union, selectors and colour maps now include `Interests`,
`Technology` and `Other` to match the backend enum. Explorer filters, the create
form and graph colours use the same list.

---

## 12. Phase 5 — conflict decision review

The chat candidate card now starts with **Review conflicts**. The backend returns
an analysis without touching memories; the reviewer then applies or changes the
decision.

### 12.1 Flow

```
MemoryCandidateCard
  │ Review conflicts
  ▼
POST /api/reasoning/analyze/{id}
  │ matched memories + decision + explanation + temporal evidence
  ▼
ReasoningDecisionPanel
  ├─ Confirm proposed ─────► POST /reasoning/{id}/confirm
  ├─ Change decision ──────► POST /reasoning/resolve/{id}
  ├─ Clarify & re-analyse ─► POST /reasoning/{id}/clarify
  └─ Reject candidate ─────► POST /reasoning/resolve/{id} {decision:"REJECT"}
                                      │
                                      ▼
                          refreshWorkspace() after the API confirms
                          (Explorer, timeline, graph, dashboard)
```

Analysis is stored on the candidate (decision, confidence, explanation,
`matched_memories`, `temporal_analysis`, `review_questions`). The card returns to
a read-only resolved state with the memory ID after execution.

### 12.2 Files

| File | Role |
| --- | --- |
| `types/reasoning.ts` | decision, review, matched-memory and resolution types |
| `services/reasoningService.ts` | analyze, get, resolve, confirm, clarify, review |
| `hooks/useExtraction.ts` | reasoning actions, busy state and candidate replacement |
| `components/chat/ReasoningDecisionPanel.tsx` | matched memories, decision evidence, actions |
| `components/chat/MemoryCandidateCard.tsx` | analyze trigger + panel host + edit lock |
| `pages/ChatPage.tsx` | notifications after analysis/resolution/clarification |

### 12.3 Safety in the UI

- The panel explicitly says nothing is written before confirmation.
- A `needs_review` case shows the questions and never applies silently.
- A failed call leaves the candidate unchanged and surfaces the API error in the
  extraction preview; no success toast is shown before the response.
- Editing is disabled once analysis exists; changing the decision or providing a
  clarification is the supported path.
