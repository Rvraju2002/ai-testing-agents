# Demo app map (system under test)

`apps/demo-app/`: a FastAPI backend serving a vanilla-TypeScript chat UI for the fictional product Acme Cloud.

## Backend: `apps/demo-app/backend/app/`

| Symbol | What it does | Notes for testers |
|---|---|---|
| [`chat`](../../../../apps/demo-app/backend/app/main.py#L36-L56) | `POST /api/chat`: crash check → demo or real mode → `ChatResponse` | 500 on "crash", 503 when real mode has no key, 502 on provider error |
| [`health`](../../../../apps/demo-app/backend/app/main.py#L31-L32) | `GET /api/health` → `{status, mode}` | used by the orchestrator and Playwright `webServer` |
| [`chat_mode`](../../../../apps/demo-app/backend/app/main.py#L22-L24) | reads `CHAT_MODE` (`demo` default, invalid → demo) | |
| [`styles`](../../../../apps/demo-app/backend/app/main.py#L65-L66) | serves `styles.css`; `/static/dist` serves compiled JS only | `src/` and `node_modules/` are never served |
| [`ChatRequest`](../../../../apps/demo-app/backend/app/models.py#L13-L23) | request schema: `message` ≤ 500 chars, stripped, not blank; `history` ≤ 50 items | boundary values: 500 OK, 501 → 422 |
| [`MAX_MESSAGE_LENGTH`](../../../../apps/demo-app/backend/app/models.py#L5) | the 500-char limit (frontend mirrors it in `MAX_LENGTH`) | change both together |
| [`HistoryItem`](../../../../apps/demo-app/backend/app/models.py#L8-L10) | `{role: user/assistant, content ≤ 4000}` | |
| [`demo_answer`](../../../../apps/demo-app/backend/app/kb.py#L90-L98) | keyword match over `FACTS`; unknown → `UNKNOWN_REPLY` | answers are deterministic |
| [`retrieve`](../../../../apps/demo-app/backend/app/kb.py#L84-L87) | context passages for a question (also used in real mode) | `context` in the response is what the eval agent judges against |
| [`FACTS`](../../../../apps/demo-app/backend/app/kb.py#L31-L67) | the knowledge base: pricing, storage, support, security, refund | single source of truth for expected answers |
| [`HALLUCINATED_REPLY`](../../../../apps/demo-app/backend/app/kb.py#L72-L75) | **planted defect**: invented founder story for "founder"/"founded" | the eval agent must flag it; do not fix |
| [`is_crash_request`](../../../../apps/demo-app/backend/app/kb.py#L101-L102) | **planted defect**: any message with the word "crash" → 500 | UI tests rely on it; do not fix |
| [`chat_completion`](../../../../apps/demo-app/backend/app/llm.py#L20-L39) | real mode: OpenAI-compatible call (OpenRouter), last 10 history turns, temperature 0 | needs `LLM_API_KEY`, `LLM_MODEL` |
| [`SYSTEM_PROMPT`](../../../../apps/demo-app/backend/app/llm.py#L9-L13) | grounds real answers in the retrieved context | |

## Frontend: `apps/demo-app/frontend/`

| Symbol | What it does |
|---|---|
| [`sendMessage`](../../../../apps/demo-app/frontend/src/app.ts#L73-L119) | validate → render user bubble → typing indicator → `fetch /api/chat` → render reply or error |
| [`validate`](../../../../apps/demo-app/frontend/src/app.ts#L62-L66) | client-side: blank → "Please enter a message.", > 500 → "Message is too long" |
| [`isChatResponse`](../../../../apps/demo-app/frontend/src/app.ts#L68-L71) | shape check; failure → "Received an invalid response from the server." |
| [`updateCounter`](../../../../apps/demo-app/frontend/src/app.ts#L45-L49) | `n / 500` counter, red class `counter--over` above the limit |
| [`addMessage`](../../../../apps/demo-app/frontend/src/app.ts#L51-L60) | renders bubbles with `textContent` (no HTML injection), sets `data-testid` |
| [`loadMode`](../../../../apps/demo-app/frontend/src/app.ts#L141-L149) | fills the mode badge from `/api/health` |

`data-testid` contract (in `index.html`): `chat-input`, `send-button`, `clear-button`, `message-list`,
`message-user`, `message-bot`, `typing-indicator`, `error-banner`, `char-counter`, `mode-badge`, `empty-state`.

**Known gap:** the frontend keeps sending the full `history`, which the backend caps at 50 items
(see [`ChatRequest`](../../../../apps/demo-app/backend/app/models.py#L13-L23)). See `docs/qa/bug-reports/`.
