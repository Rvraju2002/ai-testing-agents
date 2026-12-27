"""Optional real-LLM chat via any OpenAI-compatible API (OpenRouter by default)."""

from __future__ import annotations

import os

from openai import OpenAI

SYSTEM_PROMPT = (
    "You are the Acme Cloud support assistant. Answer ONLY using the context below. "
    "If the context does not contain the answer, say you don't know. Be concise.\n\n"
    "Context:\n{context}"
)


class LLMNotConfiguredError(RuntimeError):
    pass


def chat_completion(message: str, history: list[dict[str, str]], context: list[str]) -> str:
    api_key = os.getenv("LLM_API_KEY")
    if not api_key:
        raise LLMNotConfiguredError("CHAT_MODE=real requires LLM_API_KEY")
    client = OpenAI(
        api_key=api_key,
        base_url=os.getenv("LLM_BASE_URL", "https://openrouter.ai/api/v1"),
        timeout=60,
    )
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT.format(context="\n".join(context) or "(none)")},
        *history[-10:],
        {"role": "user", "content": message},
    ]
    response = client.chat.completions.create(
        model=os.getenv("LLM_MODEL", "meta-llama/llama-3.3-70b-instruct:free"),
        messages=messages,  # type: ignore[arg-type]
        temperature=0,
    )
    return (response.choices[0].message.content or "").strip()
