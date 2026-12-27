# AI Testing Agents — one entry point for everything.
SHELL := /bin/bash
PY := uv run --quiet python -W ignore
export MLFLOW_DISABLE_AGENT_HINT := 1
MLFLOW_URI ?= $(or $(MLFLOW_TRACKING_URI),sqlite:///mlruns.db)

.PHONY: help setup build app test-ui test-llm test-llm-real test-all test-unit lint codemap-fix mlflow showcase clean

help:  ## Show available commands
	@grep -E '^[a-z-]+:.*##' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  make %-14s %s\n", $$1, $$2}'

setup:  ## Install Python + Node dependencies and the Playwright browser
	uv sync
	cd apps/demo-app/frontend && npm ci
	cd agents/ui-test-agent && npm ci && npx playwright install --with-deps chromium
	$(MAKE) build

build:  ## Compile the demo app frontend (TypeScript)
	cd apps/demo-app/frontend && npm run build --silent

app: build  ## Run the demo chatbot on http://127.0.0.1:8000
	uv run uvicorn --app-dir apps/demo-app/backend app.main:app --port 8000

test-ui: build  ## UI Test Agent (Playwright) via the orchestrator, logged to MLflow
	$(PY) -m agents.orchestrator --only ui

test-llm:  ## LLM Evaluation Agent in demo mode (heuristic, no API key)
	$(PY) -m agents.orchestrator --only llm --eval-mode demo

test-llm-real:  ## LLM Evaluation Agent with a real LLM judge (needs LLM_API_KEY in .env)
	$(PY) -m agents.orchestrator --only llm --eval-mode real

test-all: build  ## Full workflow: app -> UI agent -> eval agent -> MLflow -> combined report
	$(PY) -m agents.orchestrator --only all --eval-mode demo

test-unit:  ## Python unit + integration tests
	uv run pytest

lint:  ## Ruff + TypeScript type checks + code-map link check
	uv run ruff check .
	uv run python scripts/check_codemap.py
	cd agents/ui-test-agent && npx tsc --noEmit
	cd apps/demo-app/frontend && npx tsc --noEmit -p .

codemap-fix:  ## Update stale file:line links in skills and QA docs after a refactor
	uv run python scripts/check_codemap.py --fix

mlflow:  ## Open the MLflow dashboard on http://127.0.0.1:5000
	uv run mlflow ui --backend-store-uri $(MLFLOW_URI) --port 5000

showcase:  ## Re-capture README screenshots + demo video (needs `make app` and `make mlflow` running)
	cd agents/ui-test-agent && node scripts/capture-showcase.ts ../../docs/assets
	cd docs/assets && ffmpeg -v error -y -i demo-walkthrough.webm -vf "fps=12,scale=880:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=128[p];[b][p]paletteuse=dither=bayer:bayer_scale=4" demo-walkthrough.gif \
	  && ffmpeg -v error -y -i demo-walkthrough.webm -c:v libx264 -pix_fmt yuv420p -crf 28 -movflags +faststart demo-walkthrough.mp4 \
	  && rm demo-walkthrough.webm

clean:  ## Delete generated reports (keeps MLflow history)
	rm -rf reports
