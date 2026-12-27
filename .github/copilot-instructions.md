# Copilot instructions

Follow [AGENTS.md](../AGENTS.md) at the repository root: architecture, commands, coding conventions,
testing requirements and security rules for this repo.

Key points:
- Run `make lint test-unit` for Python changes and `make test-ui` for UI changes; `make test-all` runs everything.
- Playwright specs use the `ChatPage` page object and `data-testid` locators only.
- Demo-mode evaluation metrics are heuristics labelled `[heuristic]`; never present them as LLM judgments.
- Never commit secrets, `.env`, `mlruns.db`, `mlruns/` or `reports/`.
- Default CI must not require API keys.
