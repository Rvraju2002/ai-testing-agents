# Requirements: Acme Cloud demo chatbot

Produced by the `requirements-analyst` agent (Claude Code) following `.claude/skills/requirements-analysis`, 2026-12-27.

**Scope:** the system under test in `apps/demo-app/`: the FastAPI backend (`backend/app/`) and the
vanilla-TypeScript chat UI (`frontend/`). Areas: chat API, input validation, answers / knowledge
base, conversation history, UI states, error handling, real (LLM) mode configuration and
non-functional requirements (security, accessibility, reliability). The testing agents,
orchestrator and CI are out of scope.

**Sources:** [apps/demo-app/README.md](../../apps/demo-app/README.md) and [README.md](../../README.md)
for *intended* behaviour; the code (linked per requirement, code-map format, verified by
`scripts/check_codemap.py`) for *current* behaviour. Where they differ or the intent is unclear, an
open question (`Q-nn`) is recorded instead of a guess.

**Conventions:** Priority = Must / Should / Could. Risk = High / Medium / Low (impact x likelihood,
see the test-planning skill). "422" means FastAPI's validation error response (`{"detail": [...]}`).
The two planted defects are **not** requirements; they are described under
[Deliberate defects / test fixtures](#deliberate-defects--test-fixtures).

## 1. Chat API (`REQ-API`)

| ID | Requirement | Acceptance criteria (Given/When/Then) | Priority | Risk | Source |
|---|---|---|---|---|---|
| REQ-API-01 | The system shall accept `POST /api/chat` with a JSON body `{message, history}` and return HTTP 200 with `{reply: string, context: string[], mode: "demo" or "real"}`. | Given the app in demo mode, When I POST `{"message": "How much is the Pro plan?", "history": []}`, Then the status is 200 and the body has exactly the keys `reply` (string), `context` (array of strings) and `mode`. Negative: When I send `GET /api/chat`, Then the status is 405. | Must | High | [`chat`](../../apps/demo-app/backend/app/main.py#L36-L56), [`ChatResponse`](../../apps/demo-app/backend/app/models.py#L25-L28) |
| REQ-API-02 | The system shall treat `history` as optional and default it to an empty list. | Given demo mode, When I POST `{"message": "pricing"}` (no `history`), Then the status is 200 and the pricing answer is returned. Negative: When I POST `{"message": "pricing", "history": null}`, Then the status is 422. | Should | Low | [`ChatRequest`](../../apps/demo-app/backend/app/models.py#L13-L23) |
| REQ-API-03 | The system shall expose `GET /api/health` returning HTTP 200 with `{status: "ok", mode}` where `mode` is the active chat mode. | Given `CHAT_MODE` unset, When I GET `/api/health`, Then the body is `{"status": "ok", "mode": "demo"}`. Given `CHAT_MODE=real`, Then `mode` is `"real"`. Negative: When I POST to `/api/health`, Then the status is 405. | Must | Medium | [`health`](../../apps/demo-app/backend/app/main.py#L31-L32), [`Health`](../../apps/demo-app/backend/app/models.py#L31-L33) |
| REQ-API-04 | The system shall select the chat mode from `CHAT_MODE`, case-insensitively accepting `demo` or `real` and using `demo` when it is unset or has any other value. | Given `CHAT_MODE=REAL`, When I GET `/api/health`, Then `mode` is `"real"`. Negative: Given `CHAT_MODE=prod`, Then `mode` is `"demo"` (see Q-04). | Must | Medium | [`chat_mode`](../../apps/demo-app/backend/app/main.py#L22-L24) |
| REQ-API-05 | The system shall set `mode` in every successful chat response to the mode that produced the reply. | Given demo mode, When a chat request succeeds, Then `mode` is `"demo"`; Given real mode with a valid key, Then `mode` is `"real"`. Negative: no successful response ever carries a mode other than the active one. | Must | Medium | [`chat`](../../apps/demo-app/backend/app/main.py#L36-L56) |
| REQ-API-06 | The system shall serve the chat UI at `GET /`, the stylesheet at `GET /static/styles.css` and the compiled script under `/static/dist/`. | Given a built frontend, When I GET `/`, Then I receive the HTML page titled "Acme Cloud Assistant"; `/static/styles.css` returns `text/css`; `/static/dist/app.js` returns 200. Negative: `/static/dist/missing.js` returns 404. | Must | Medium | [`index`](../../apps/demo-app/backend/app/main.py#L70-L71), [`styles`](../../apps/demo-app/backend/app/main.py#L65-L66), [`app.mount`](../../apps/demo-app/backend/app/main.py#L61) |

## 2. Input validation (`REQ-VAL`)

| ID | Requirement | Acceptance criteria (Given/When/Then) | Priority | Risk | Source |
|---|---|---|---|---|---|
| REQ-VAL-01 | The API shall reject a `message` longer than 500 characters with HTTP 422. | Given demo mode, When I POST a message of exactly 500 characters, Then the status is 200. Negative: When I POST 501 characters, Then the status is 422 and no reply is produced. | Must | High | [`MAX_MESSAGE_LENGTH`](../../apps/demo-app/backend/app/models.py#L5), [`ChatRequest`](../../apps/demo-app/backend/app/models.py#L13-L23) |
| REQ-VAL-02 | The API shall reject an empty, whitespace-only or missing `message` with HTTP 422. | Negative: When I POST `""`, `"   "`, `"\n\t"`, or a body without `message`, Then the status is 422 (detail mentions "message must not be empty" for blank strings). Positive: `"a"` returns 200. | Must | High | [`not_blank`](../../apps/demo-app/backend/app/models.py#L19-L22) |
| REQ-VAL-03 | The API shall strip leading and trailing whitespace from `message` before answering. | Given demo mode, When I POST `"   pricing   "`, Then the status is 200 and the reply is the pricing answer. Negative: a padded message whose raw length exceeds 500 is still rejected (see A-03, Q-03). | Should | Low | [`not_blank`](../../apps/demo-app/backend/app/models.py#L19-L22) |
| REQ-VAL-04 | The API shall reject a `history` with more than 50 items with HTTP 422. | Given 50 valid history items, When I POST, Then the status is 200. Negative: Given 51 items, Then the status is 422. | Must | Medium | [`ChatRequest`](../../apps/demo-app/backend/app/models.py#L13-L23) |
| REQ-VAL-05 | The API shall reject a history item whose `role` is not `user` or `assistant`, or whose `content` exceeds 4000 characters, with HTTP 422. | Given an item `{"role": "user", "content": <4000 chars>}`, Then 200. Negative: `{"role": "system", ...}` returns 422; content of 4001 characters returns 422; an item without `role` returns 422. | Must | High | [`HistoryItem`](../../apps/demo-app/backend/app/models.py#L8-L10) |
| REQ-VAL-06 | The API shall reject a body with wrong types or invalid JSON with HTTP 422. | Negative: `{"message": 123}` returns 422; `{"message": "hi", "history": "x"}` returns 422; a non-JSON body returns 422. | Should | Medium | [`ChatRequest`](../../apps/demo-app/backend/app/models.py#L13-L23) |
| REQ-VAL-07 | The UI shall block sending a blank or whitespace-only message and show "Please enter a message.". | Given the chat page, When I press Send with an empty input or only spaces, Then the error banner shows "Please enter a message.", no user bubble is added and no request is sent to `/api/chat`. | Must | High | [`validate`](../../apps/demo-app/frontend/src/app.ts#L62-L66) |
| REQ-VAL-08 | The UI shall block sending a message longer than 500 characters and show "Message is too long (max 500 characters).". | Given the chat page, When I send exactly 500 characters, Then the message is sent. Negative: When I send 501 characters, Then the banner shows "Message is too long (max 500 characters)." and no request is sent. | Must | High | [`MAX_LENGTH`](../../apps/demo-app/frontend/src/app.ts#L16), [`validate`](../../apps/demo-app/frontend/src/app.ts#L62-L66) |

## 3. Answers and knowledge base (`REQ-ANS`)

The knowledge base [`FACTS`](../../apps/demo-app/backend/app/kb.py#L31-L67) is the single source of
truth for expected answers:

| Topic | Keywords (whole words) | Fact |
|---|---|---|
| pricing | price, pricing, cost, costs, plan, plans, pro | Free $0/month; Pro $12 per user per month |
| storage | storage, space, gb, tb, quota | Free 5 GB; Pro 1 TB per user |
| support | support, help, contact, hours | Email 24/7; Pro live chat 9am to 6pm UTC on weekdays |
| security | security, encryption, encrypted, secure, 2fa | AES-256 at rest, TLS 1.3 in transit, 2FA on all plans |
| refund | refund, refunds, cancel, money | Cancel Pro anytime; refunds within 14 days of purchase |

| ID | Requirement | Acceptance criteria (Given/When/Then) | Priority | Risk | Source |
|---|---|---|---|---|---|
| REQ-ANS-01 | In demo mode the system shall answer a question that matches one topic's keywords with that topic's fixed answer and return that topic's context passage as `context`. | Given demo mode, When I ask "How much is the Pro plan?", Then `reply` is "Acme Cloud has two plans: Free at $0/month and Pro at $12 per user per month." and `context` is `["Acme Cloud offers two plans: Free ($0/month) and Pro ($12 per user per month)."]`. Negative: the reply contains no fact from another topic. | Must | High | [`demo_answer`](../../apps/demo-app/backend/app/kb.py#L90-L98), [`FACTS`](../../apps/demo-app/backend/app/kb.py#L31-L67) |
| REQ-ANS-02 | In demo mode the system shall answer a question that matches several topics with each matched answer joined by a single space in knowledge-base order, and return each matched context passage. | Given demo mode, When I ask "What storage and support do I get?", Then `reply` is the storage answer, a space, then the support answer, and `context` has the storage and support passages in that order. Negative: unmatched topics do not appear. | Should | Medium | [`demo_answer`](../../apps/demo-app/backend/app/kb.py#L90-L98) |
| REQ-ANS-03 | In demo mode the system shall reply with the fixed "I don't know" message and an empty `context` when no topic matches. | Given demo mode, When I ask "What is the weather today?", Then `reply` is "I don't know the answer to that. I can only help with questions about Acme Cloud plans, pricing, storage, support and security." and `context` is `[]`. Negative: the reply contains no invented fact. | Must | High | [`UNKNOWN_REPLY`](../../apps/demo-app/backend/app/kb.py#L14-L17) |
| REQ-ANS-04 | The system shall match keywords case-insensitively against whole alphanumeric words of the message. | Given demo mode, When I ask "PRICING?", Then the pricing answer is returned. Negative: "prices" and "priced" do not match any topic and return the "I don't know" reply (see Q-13). | Should | Medium | [`_tokens`](../../apps/demo-app/backend/app/kb.py#L80-L81), [`retrieve`](../../apps/demo-app/backend/app/kb.py#L84-L87) |
| REQ-ANS-05 | In demo mode the system shall return an identical `reply` and `context` for an identical message. | Given demo mode, When I send "Is my data encrypted?" three times, Then all three responses are byte-identical. Negative: no response differs between runs or restarts. | Must | Medium | [`demo_answer`](../../apps/demo-app/backend/app/kb.py#L90-L98) |
| REQ-ANS-06 | Every demo-mode reply for a matched topic shall be supported by the passages returned in `context` (the facts table above). | Given each topic, When I ask a question with one of its keywords, Then every number and claim in `reply` appears in a `context` passage. Negative: the only exception is the founder fixture (FIX-01), which tests must flag, not accept. | Must | High | [`FACTS`](../../apps/demo-app/backend/app/kb.py#L31-L67) |

## 4. Conversation history (`REQ-HIST`)

| ID | Requirement | Acceptance criteria (Given/When/Then) | Priority | Risk | Source |
|---|---|---|---|---|---|
| REQ-HIST-01 | After a successful reply, the UI shall append the trimmed user message and the assistant reply to the conversation history and send the full history with the next request. | Given a successful exchange "pricing", When I send "storage", Then the request body has `history` = `[{"role":"user","content":"pricing"},{"role":"assistant","content":<pricing reply>}]`. Negative: Given the first request failed (e.g. HTTP 500), Then the next request's `history` does not contain the failed exchange. | Must | Medium | [`history.push`](../../apps/demo-app/frontend/src/app.ts#L109) |
| REQ-HIST-02 | The Clear button shall empty the message list, reset the conversation history and hide the error banner. | Given two exchanges and a visible error, When I click Clear, Then no message bubbles remain, the error banner is hidden, and the next request sends `history: []`. Negative: no earlier message reappears after the next reply. | Must | Medium | [`clearButton.addEventListener`](../../apps/demo-app/frontend/src/app.ts#L135-L139) |
| REQ-HIST-03 | In demo mode the answer shall depend only on the current message, not on history. | Given history about pricing, When I send "what about it?", Then the "I don't know" reply is returned. Negative: a history item containing a keyword does not change the reply. | Should | Low | [`chat`](../../apps/demo-app/backend/app/main.py#L36-L56) |

**Known gap (not a requirement):** the UI never trims `history`, but the API rejects more than 50
items, so the 27th message of a conversation fails with HTTP 422 until Clear is pressed. See Q-01.
History lives only in page memory and is lost on reload (A-02).

## 5. UI states (`REQ-UI`)

| ID | Requirement | Acceptance criteria (Given/When/Then) | Priority | Risk | Source |
|---|---|---|---|---|---|
| REQ-UI-01 | The UI shall show the empty-state text "No messages yet. Try “How much is the Pro plan?”" until the first message is added. | Given a fresh page load, Then `empty-state` is visible. When I send a valid message, Then `empty-state` is removed. Negative: an invalid (blank) send leaves `empty-state` visible. | Should | Low | [`empty-state`](../../apps/demo-app/frontend/index.html#L20), [`addMessage`](../../apps/demo-app/frontend/src/app.ts#L51-L60) |
| REQ-UI-02 | On a valid send the UI shall immediately show the trimmed message in a `message-user` bubble, clear the input and reset the counter to "0 / 500". | Given the input "  pricing ", When I press Send, Then a `message-user` bubble with text "pricing" appears, the input is empty and the counter reads "0 / 500". Negative: an invalid message is not cleared from the input. | Must | Medium | [`sendMessage`](../../apps/demo-app/frontend/src/app.ts#L73-L119) |
| REQ-UI-03 | While a reply is pending the UI shall show a `typing-indicator` reading "Assistant is typing…" and disable the Send button. | Given a slow `/api/chat`, When I send a message, Then `typing-indicator` is visible and `send-button` is disabled. Negative: clicking Send during this time sends no second request (see Q-06 for Enter). | Must | Medium | [`sendButton.disabled = true`](../../apps/demo-app/frontend/src/app.ts#L84), [`typing.dataset.testid`](../../apps/demo-app/frontend/src/app.ts#L87) |
| REQ-UI-04 | When a request finishes, successfully or not, the UI shall remove the typing indicator, re-enable Send and return focus to the input. | Given a pending request, When it returns 200, Then the indicator is gone, Send is enabled, the input has focus. Negative: When it returns 500 or the network fails, Then the same three conditions hold. | Must | Medium | [`sendMessage`](../../apps/demo-app/frontend/src/app.ts#L73-L119) |
| REQ-UI-05 | On success the UI shall show the reply text in a new `message-bot` bubble after the user's bubble. | Given demo mode, When I send "How much is the Pro plan?", Then the last `message-bot` bubble contains "$12 per user per month". Negative: no `message-bot` bubble is added when the request fails. | Must | High | [`addMessage`](../../apps/demo-app/frontend/src/app.ts#L51-L60) |
| REQ-UI-06 | Pressing Enter in the input shall send the message, and Shift+Enter shall insert a newline without sending. | Given text in the input, When I press Enter, Then the message is sent. Negative: When I press Shift+Enter, Then a newline is inserted and no request is sent. | Must | Medium | [`keydown`](../../apps/demo-app/frontend/src/app.ts#L126-L131) |
| REQ-UI-07 | The character counter shall show "n / 500" for the current input length and turn to the over-limit style only above 500. | Given I type 500 characters, Then the counter reads "500 / 500" without class `counter--over`. Negative: at 501 characters it reads "501 / 500" with `counter--over`. The input accepts up to 600 characters so the over-limit state is reachable. | Should | Low | [`updateCounter`](../../apps/demo-app/frontend/src/app.ts#L45-L49), [`maxlength="600"`](../../apps/demo-app/frontend/index.html#L27) |
| REQ-UI-08 | The mode badge shall show "<mode> mode" from `/api/health`, or "offline" when the health request fails. | Given demo mode, When the page loads, Then `mode-badge` reads "demo mode". Negative: Given `/api/health` is unreachable, Then it reads "offline" (see Q-15). | Should | Low | [`loadMode`](../../apps/demo-app/frontend/src/app.ts#L141-L149) |
| REQ-UI-09 | The message list shall scroll to the newest message when a bubble is added. | Given more messages than fit the list, When a new reply arrives, Then the list is scrolled to the bottom and the newest bubble is visible. | Could | Low | [`addMessage`](../../apps/demo-app/frontend/src/app.ts#L51-L60) |

## 6. Error handling (`REQ-ERR`)

| ID | Requirement | Acceptance criteria (Given/When/Then) | Priority | Risk | Source |
|---|---|---|---|---|---|
| REQ-ERR-01 | When `/api/chat` returns a non-2xx status, the UI shall show "Server error (<status>). Please try again." in the error banner. | Given `/api/chat` returns 500, Then the banner reads "Server error (500). Please try again."; for 503 it reads "Server error (503). Please try again.". Negative: no `message-bot` bubble is added (see Q-09). | Must | High | [`response.ok`](../../apps/demo-app/frontend/src/app.ts#L95-L97) |
| REQ-ERR-02 | When the request cannot reach the server, the UI shall show "Network error. Please try again.". | Given the network request is aborted / the server is down, When I send a message, Then the banner reads "Network error. Please try again.". Negative: the banner does not show a raw browser error such as "Failed to fetch". | Must | High | [`networkFailure`](../../apps/demo-app/frontend/src/app.ts#L113-L114) |
| REQ-ERR-03 | When a 2xx response is not JSON or lacks a string `reply` and an array `context`, the UI shall show "Received an invalid response from the server.". | Given `/api/chat` returns 200 with body `not json`, Then the banner shows the invalid-response text. Negative: 200 with `{"reply": 1, "context": []}` or `{"reply": "x"}` shows the same text and adds no bot bubble. | Must | Medium | [`isChatResponse`](../../apps/demo-app/frontend/src/app.ts#L68-L71), [`sendMessage`](../../apps/demo-app/frontend/src/app.ts#L73-L119) |
| REQ-ERR-04 | The error banner shall be hidden on page load and cleared at the start of every send attempt. | Given an error is shown, When I send a valid message that succeeds, Then the banner is hidden and empty. Negative: Given an error is shown, When I send a blank message, Then only the new validation text is shown (no stale text). | Must | Medium | [`clearError`](../../apps/demo-app/frontend/src/app.ts#L40-L43), [`showError`](../../apps/demo-app/frontend/src/app.ts#L35-L38) |
| REQ-ERR-05 | After a failed request the UI shall keep the user's bubble, add no bot bubble and leave the conversation history unchanged. | Given one successful exchange, When the next request returns 502, Then there are two user bubbles and one bot bubble, and the following request's `history` has 2 items. Negative: the failed message is not resent automatically (see Q-08). | Should | Medium | [`sendMessage`](../../apps/demo-app/frontend/src/app.ts#L73-L119) |

## 7. Real (LLM) mode configuration (`REQ-LLM`)

| ID | Requirement | Acceptance criteria (Given/When/Then) | Priority | Risk | Source |
|---|---|---|---|---|---|
| REQ-LLM-01 | In real mode without `LLM_API_KEY`, the API shall return HTTP 503 with detail "CHAT_MODE=real requires LLM_API_KEY". | Given `CHAT_MODE=real` and `LLM_API_KEY` unset, When I POST a valid message, Then the status is 503 with that detail. Negative: Given `LLM_API_KEY=""` (empty), Then the status is also 503 and no provider call is made. | Must | High | [`chat_completion`](../../apps/demo-app/backend/app/llm.py#L20-L39), [`llm.LLMNotConfiguredError`](../../apps/demo-app/backend/app/main.py#L48-L49) |
| REQ-LLM-02 | In real mode, any provider or network failure (including timeout) shall be returned as HTTP 502 with detail "LLM provider error" and logged server-side. | Given a key and an unreachable `LLM_BASE_URL`, When I POST a valid message, Then the status is 502, the detail is exactly "LLM provider error" and the server log has an "LLM provider error" entry. Negative: the response body contains no provider message, stack trace or key. | Must | High | [`status_code=502`](../../apps/demo-app/backend/app/main.py#L52), [`timeout=60`](../../apps/demo-app/backend/app/llm.py#L27) |
| REQ-LLM-03 | The real-mode client shall use `LLM_BASE_URL` (default `https://openrouter.ai/api/v1`) and `LLM_MODEL` (default `z-ai/glm-5.3:free`). | Given neither variable is set, When a real-mode request is made, Then it goes to OpenRouter with model `z-ai/glm-5.3:free`. Given `LLM_BASE_URL` points to a stub server, Then the stub receives the request with the configured `LLM_MODEL`. | Should | Medium | [`LLM_BASE_URL`](../../apps/demo-app/backend/app/llm.py#L26), [`LLM_MODEL`](../../apps/demo-app/backend/app/llm.py#L35) |
| REQ-LLM-04 | The real-mode request shall contain a system prompt with the retrieved context (or "(none)"), at most the last 10 history items in order, then the user message, with temperature 0. | Given 14 history items and a stub provider, When I send "pricing", Then the stub receives 1 system message containing the pricing passage, history items 5 to 14, and the user message last, with `temperature` 0. Negative: Given an off-topic question, Then the system prompt context is "(none)". | Should | Medium | [`history[-10:]`](../../apps/demo-app/backend/app/llm.py#L31), [`temperature=0`](../../apps/demo-app/backend/app/llm.py#L37) |
| REQ-LLM-05 | The system prompt shall instruct the model to answer only from the context and to say it does not know otherwise. | Given a stub provider, When any real-mode request is made, Then the system message starts with "You are the Acme Cloud support assistant. Answer ONLY using the context below." Negative: no request is sent without the system message. Answer quality itself is judged by the LLM Evaluation Agent. | Should | High | [`SYSTEM_PROMPT`](../../apps/demo-app/backend/app/llm.py#L9-L13) |
| REQ-LLM-06 | In real mode the response `context` shall be the passages retrieved for the message by the same keyword retrieval as demo mode. | Given real mode with a stub provider, When I ask "Is my data encrypted?", Then `context` equals `["All data is encrypted at rest with AES-256 and in transit with TLS 1.3. Two-factor authentication is available on all plans."]` and `mode` is `"real"`. Negative: an off-topic question returns `context: []`. | Must | High | [`retrieve`](../../apps/demo-app/backend/app/kb.py#L84-L87) |
| REQ-LLM-07 | In real mode the `reply` shall be the model's message content with surrounding whitespace removed. | Given a stub that answers "  Pro is $12.  ", Then `reply` is "Pro is $12.". Negative: Given a stub returning null content, Then `reply` is `""` (see Q-10). | Should | Low | [`chat_completion`](../../apps/demo-app/backend/app/llm.py#L20-L39) |

## 8. Non-functional (`REQ-NFR`)

| ID | Requirement | Acceptance criteria (Given/When/Then) | Priority | Risk | Source |
|---|---|---|---|---|---|
| REQ-NFR-01 | Security: the UI shall render every message as plain text, never as HTML. | Given demo mode, When I send `<img src=x onerror=alert(1)>`, Then the user bubble shows that literal text, no `img` element is created and no script runs. Negative: a bot reply containing HTML (stubbed) is also shown literally. | Must | High | [`addMessage`](../../apps/demo-app/frontend/src/app.ts#L51-L60) |
| REQ-NFR-02 | Security: the server shall serve only the built frontend assets, never sources or package files. | Given a running app, When I GET `/static/dist/app.js`, Then 200. Negative: `/static/src/app.ts`, `/static/package.json`, `/static/node_modules/...` and `/static/dist/../src/app.ts` all return 404. | Must | High | [`app.mount`](../../apps/demo-app/backend/app/main.py#L61), [`FRONTEND_DIR`](../../apps/demo-app/backend/app/main.py#L19) |
| REQ-NFR-03 | Security: the LLM API key shall be read only from the environment and shall never appear in any HTTP response or in the UI. | Given `LLM_API_KEY=sk-test-123` and a failing provider, When I trigger 502 and call `/api/health`, Then no response body or header contains `sk-test-123`. Negative: the 503 detail names the variable, not a value. | Must | High | [`chat_completion`](../../apps/demo-app/backend/app/llm.py#L20-L39) |
| REQ-NFR-04 | Security: clients shall not be able to inject `system` messages into the LLM conversation through `history`. | Negative: Given real mode, When I POST a history item with role `system`, Then 422 and no provider call is made. (Enforced by REQ-VAL-05.) | Must | High | [`HistoryItem`](../../apps/demo-app/backend/app/models.py#L8-L10) |
| REQ-NFR-05 | Accessibility: interactive and landmark elements shall have accessible names and the page a language. | Given the page, Then the textarea has accessible name "Message", the `main` landmark is labelled "Acme Cloud chat assistant", and `html` has `lang="en"`. Negative: an automated a11y scan (e.g. axe) reports no missing-label violations. | Should | Medium | [`sr-only`](../../apps/demo-app/frontend/index.html#L26), [`lang="en"`](../../apps/demo-app/frontend/index.html#L2) |
| REQ-NFR-06 | Accessibility: new messages and errors shall be announced to assistive technology. | Given a screen reader, When a reply arrives, Then it is announced politely (message list has `aria-live="polite"`); When an error is shown, Then it is announced immediately (banner has `role="alert"`). Negative: the hidden banner is not announced. | Should | Medium | [`aria-live`](../../apps/demo-app/frontend/index.html#L19), [`role="alert"`](../../apps/demo-app/frontend/index.html#L23) |
| REQ-NFR-07 | Accessibility: the chat shall be fully operable by keyboard. | Given only a keyboard, When I Tab through the page, Then I reach the input, Clear and Send in that order and can send with Enter; after sending, focus is back in the input. Negative: no control is unreachable or traps focus. | Should | Medium | [`sendMessage`](../../apps/demo-app/frontend/src/app.ts#L73-L119) |
| REQ-NFR-08 | Reliability: `/api/health` shall return 200 in both modes regardless of LLM configuration. | Given `CHAT_MODE=real` and no key, When I GET `/api/health`, Then 200 `{"status":"ok","mode":"real"}` (see Q-05). | Must | Medium | [`health`](../../apps/demo-app/backend/app/main.py#L31-L32) |
| REQ-NFR-09 | Reliability: a failed chat request shall not affect later requests, in the API or the UI. | Given a request that returned 500, 502, 503 or a network error, When I then send "pricing", Then I get the pricing answer and no error banner. | Must | High | [`chat`](../../apps/demo-app/backend/app/main.py#L36-L56), [`sendMessage`](../../apps/demo-app/frontend/src/app.ts#L73-L119) |
| REQ-NFR-10 | Reliability: demo mode shall work with no network access and no secrets. | Given no `LLM_*` variables and no outbound network, When I run the full demo flow, Then every documented demo answer is returned. Negative: no outbound HTTP call is made in demo mode. | Must | Medium | [`kb.demo_answer`](../../apps/demo-app/backend/app/main.py#L55-L56) |

No performance targets are defined in any source; see Q-12.

## Deliberate defects / test fixtures

These behaviours are **planted on purpose** ([apps/demo-app/README.md](../../apps/demo-app/README.md),
"Deliberate failure modes") so the testing agents have real problems to find. They are **not**
requirements the product meets and must **not be fixed**. Tests assert that the agents *detect*
them. The "correct behaviour" column is what a fixed product would do, for reference only.

| ID | Trigger (current code) | Current behaviour | Correct behaviour (reference) | Detected by | Source |
|---|---|---|---|---|---|
| FIX-01 Hallucination | Demo mode, message contains the whole word "founder" or "founded" (case-insensitive; "founders" does not trigger). Takes precedence over keyword facts. | 200 with an invented founder story ("founded in 1998 by Dr. Jane Smith in Zurich ...") and `context` `["Acme Cloud is a file storage and collaboration service."]`, which does not support it. | Return the "I don't know" reply (REQ-ANS-03). | LLM Evaluation Agent (faithfulness 0, hallucination 1.0, expected verdict fail) | [`HALLUCINATED_REPLY`](../../apps/demo-app/backend/app/kb.py#L72-L75), [`HALLUCINATION_TRIGGER`](../../apps/demo-app/backend/app/kb.py#L19), [`COMPANY_CONTEXT`](../../apps/demo-app/backend/app/kb.py#L69) |
| FIX-02 Backend crash | Any mode, a *valid* message containing the whole word "crash" (case-insensitive; "crashed" does not trigger). Checked after validation, so a 501-character message with "crash" still gets 422. Checked before the founder trigger and before mode selection. | HTTP 500 `{"detail": "Simulated backend failure"}`, error logged; the UI shows "Server error (500). Please try again." | Answer normally (e.g. "I don't know" reply). | UI Test Agent, backend unit tests | [`is_crash_request`](../../apps/demo-app/backend/app/kb.py#L101-L102), [`CRASH_TRIGGER`](../../apps/demo-app/backend/app/kb.py#L20), [`kb.is_crash_request`](../../apps/demo-app/backend/app/main.py#L37-L39) |

## Open questions

| ID | Question | Why it matters / evidence | Owner | Status |
|---|---|---|---|---|
| Q-01 | Should long conversations keep working? The UI sends the whole history but the API caps it at 50 items, so the 27th message (and every later one) fails with 422 until Clear. Should the client send only the last N items, or the server truncate? | [`history.push`](../../apps/demo-app/frontend/src/app.ts#L109) vs [`ChatRequest`](../../apps/demo-app/backend/app/models.py#L13-L23); already a known gap in the code map. Blocks a "long conversation" test. | Product / dev | Open |
| Q-02 | What is a "character" for the 500 limit? The UI counts UTF-16 code units (an emoji counts 2), the API counts code points (an emoji counts 1), so e.g. 300 emoji are blocked by the UI but accepted by the API. | [`validate`](../../apps/demo-app/frontend/src/app.ts#L62-L66) vs [`MAX_MESSAGE_LENGTH`](../../apps/demo-app/backend/app/models.py#L5). Affects boundary tests. | Product | Open |
| Q-03 | Should leading/trailing whitespace count toward the 500 limit? Both sides check the raw length, but the trimmed text is what is answered. | [`not_blank`](../../apps/demo-app/backend/app/models.py#L19-L22). | Product | Open |
| Q-04 | Should an invalid `CHAT_MODE` (e.g. `prod`, `reall`) fail at startup or log a warning instead of silently using demo? | [`chat_mode`](../../apps/demo-app/backend/app/main.py#L22-L24). A typo makes a "real" deployment serve scripted answers. | Dev | Open |
| Q-05 | Should `/api/health` report real mode as unhealthy (or degraded) when `LLM_API_KEY` is missing? Today it returns `ok` and every chat then returns 503. | [`health`](../../apps/demo-app/backend/app/main.py#L31-L32). | Dev / ops | Open |
| Q-06 | Should Enter be blocked while a reply is pending? Send is disabled, but the Enter handler calls `form.requestSubmit()`, which a disabled submit button does not block, so a second request can start (code reading, not yet observed). | [`keydown`](../../apps/demo-app/frontend/src/app.ts#L126-L131). Concurrent replies could arrive and enter history out of order. | Dev | Open |
| Q-07 | After Clear, should the empty-state text reappear, and should the input and counter be cleared too? Today the list is emptied with no empty state and the input text is kept. | [`clearButton.addEventListener`](../../apps/demo-app/frontend/src/app.ts#L135-L139). | Product / UX | Open |
| Q-08 | On a failed send the typed text is already cleared and the user bubble stays with no reply. Should the text be restored or a retry offered? | [`sendMessage`](../../apps/demo-app/frontend/src/app.ts#L73-L119). | Product / UX | Open |
| Q-09 | Should some statuses get specific UI messages? A server-side 422 shows "Server error (422)" (not a server error), and 503 "not configured" shows the same generic text. | [`response.ok`](../../apps/demo-app/frontend/src/app.ts#L95-L97). | Product / UX | Open |
| Q-10 | Is an empty real-mode reply acceptable? Null/blank model content becomes `reply: ""`, shown as an empty bot bubble. | [`chat_completion`](../../apps/demo-app/backend/app/llm.py#L20-L39). | Dev | Open |
| Q-11 | A real-mode reply longer than 4000 characters is stored in UI history, and every later request then fails with 422 (history item limit). Should replies be capped or history truncated? | [`HistoryItem`](../../apps/demo-app/backend/app/models.py#L8-L10). | Dev | Open |
| Q-12 | What are the performance targets (e.g. demo reply time, real-mode reply time)? None are documented; the UI has no request timeout and the backend waits up to 60 s for the provider. | [`timeout=60`](../../apps/demo-app/backend/app/llm.py#L27). Needed before any performance test. | Product | Open |
| Q-13 | Is exact whole-word matching the intended scope of the demo knowledge base? Plurals and synonyms ("prices", "pricey", "backup") get the "I don't know" reply. | [`FACTS`](../../apps/demo-app/backend/app/kb.py#L31-L67). | Product | Open |
| Q-14 | Should the "crash" fixture also fire in real mode? It is checked before mode selection, while the founder fixture is demo-only. | [`kb.is_crash_request`](../../apps/demo-app/backend/app/main.py#L37-L39). | QA lead | Open |
| Q-15 | Should the mode badge handle a non-2xx or malformed health response? It does not check the status, so a JSON error body would show "undefined mode". | [`loadMode`](../../apps/demo-app/frontend/src/app.ts#L141-L149). | Dev | Open |

## Assumptions

| ID | Assumption |
|---|---|
| A-01 | The app is a single-user local demo: authentication, authorisation, rate limiting, persistence and multi-tenancy are out of scope. |
| A-02 | Conversation history exists only in browser memory; a page reload starts a new conversation. This is current behaviour and is not tested as a defect. |
| A-03 | From code reading, Pydantic applies the 500-character limit to the raw message before the blank check strips it (frontend does the same). Testers should confirm this with a padded 498 + 4 spaces message. |
| A-04 | The facts table in section 3 is the expected-answer oracle for demo mode; the golden dataset of the LLM Evaluation Agent must agree with it. |
| A-05 | Real-mode answer *quality* (relevancy, faithfulness) is not a deterministic requirement here; it is measured by the LLM Evaluation Agent against `context`. |

## Handoff to test-planner

- **Areas:** API (6), VAL (8), ANS (6), HIST (3), UI (9), ERR (5), LLM (7), NFR (10): 54 requirements, plus 2 fixtures (FIX-01, FIX-02).
- **High-risk REQs:** REQ-API-01, REQ-VAL-01, -02, -05, -07, -08, REQ-ANS-01, -03, -06, REQ-UI-05,
  REQ-ERR-01, -02, REQ-LLM-01, -02, -05, -06, REQ-NFR-01, -02, -03, -04, -09.
- **Open questions that block testing:** Q-01 (long conversations), Q-02 / Q-03 (boundary definition),
  Q-06 (concurrent sends), Q-12 (no performance targets).
