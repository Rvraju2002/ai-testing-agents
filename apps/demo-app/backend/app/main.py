"""Acme Cloud demo chatbot: the system under test."""

from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Literal, cast

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app import kb, llm
from app.models import ChatRequest, ChatResponse, Health

logger = logging.getLogger("demo-app")

FRONTEND_DIR = Path(__file__).resolve().parents[2] / "frontend"


def chat_mode() -> Literal["demo", "real"]:
    mode = os.getenv("CHAT_MODE", "demo").lower()
    return cast(Literal["demo", "real"], mode if mode in ("demo", "real") else "demo")


app = FastAPI(title="Acme Cloud Demo Chatbot", version="0.1.0")


@app.get("/api/health", response_model=Health)
def health() -> Health:
    return Health(status="ok", mode=chat_mode())


@app.post("/api/chat", response_model=ChatResponse)
def chat(request: ChatRequest) -> ChatResponse:
    if kb.is_crash_request(request.message):
        logger.error("Simulated backend failure triggered")
        raise HTTPException(status_code=500, detail="Simulated backend failure")

    mode = chat_mode()
    if mode == "real":
        context = kb.retrieve(request.message)
        try:
            reply = llm.chat_completion(
                request.message, [h.model_dump() for h in request.history], context
            )
        except llm.LLMNotConfiguredError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        except Exception as exc:  # provider/network errors
            logger.exception("LLM provider error")
            raise HTTPException(status_code=502, detail="LLM provider error") from exc
        return ChatResponse(reply=reply, context=context, mode="real")

    reply, context = kb.demo_answer(request.message)
    return ChatResponse(reply=reply, context=context, mode="demo")


# Serve only built assets: never src/, package.json or node_modules/.
if (FRONTEND_DIR / "dist").exists():
    app.mount("/static/dist", StaticFiles(directory=FRONTEND_DIR / "dist"), name="dist")


@app.get("/static/styles.css", include_in_schema=False)
def styles() -> FileResponse:
    return FileResponse(FRONTEND_DIR / "styles.css", media_type="text/css")


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(FRONTEND_DIR / "index.html")
