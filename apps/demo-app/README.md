# Acme Cloud Demo Chatbot (system under test)

A small, self-contained chatbot for the fictional product **Acme Cloud**. It exists so the
testing agents have a realistic target, including deliberate failure modes.

| Endpoint | Purpose |
|---|---|
| `GET /` | Chat UI (static HTML + compiled TypeScript) |
| `GET /api/health` | `{status, mode}` |
| `POST /api/chat` | `{message, history}` → `{reply, context, mode}` |

## Modes

- **`CHAT_MODE=demo`** (default): deterministic answers from a small knowledge base
  (`backend/app/kb.py`). `context` contains the passages the answer was grounded on.
- **`CHAT_MODE=real`**: retrieves the same context and asks an OpenAI-compatible LLM
  (OpenRouter by default; `LLM_API_KEY`, `LLM_MODEL`, `LLM_BASE_URL`).

## Deliberate failure modes (for testing)

| Input | Behaviour | Tested by |
|---|---|---|
| Mentions "founder" / "founded" | Hallucinated answer, not supported by context | LLM Eval Agent |
| Contains the word "crash" | HTTP 500 | UI Test Agent, unit tests |
| Empty / whitespace | HTTP 422 + UI validation | UI Test Agent, unit tests |
| Over 500 characters | HTTP 422 + UI validation | UI Test Agent, unit tests |
| Off-topic question | "I don't know" reply | both agents |

## Run

```bash
make app        # from the repo root: builds the frontend, serves on http://127.0.0.1:8000
```
