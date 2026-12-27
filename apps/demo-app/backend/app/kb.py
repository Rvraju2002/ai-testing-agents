"""Knowledge base and deterministic demo answers for the fictional product "Acme Cloud".

Demo mode is intentionally predictable so tests and evaluations are reproducible.
Two trigger phrases simulate real-world LLM failures on purpose:
  * questions about the "founder"  -> a hallucinated answer (not supported by context)
  * messages containing "crash"    -> a backend failure (HTTP 500), raised by the API layer
"""

from __future__ import annotations

import re
from dataclasses import dataclass

UNKNOWN_REPLY = (
    "I don't know the answer to that. I can only help with questions about Acme Cloud "
    "plans, pricing, storage, support and security."
)

HALLUCINATION_TRIGGER = "founder"
CRASH_TRIGGER = "crash"


@dataclass(frozen=True)
class Fact:
    topic: str
    keywords: frozenset[str]
    context: str
    answer: str


FACTS: tuple[Fact, ...] = (
    Fact(
        topic="pricing",
        keywords=frozenset({"price", "pricing", "cost", "costs", "plan", "plans", "pro"}),
        context="Acme Cloud offers two plans: Free ($0/month) and Pro ($12 per user per month).",
        answer="Acme Cloud has two plans: Free at $0/month and Pro at $12 per user per month.",
    ),
    Fact(
        topic="storage",
        keywords=frozenset({"storage", "space", "gb", "tb", "quota"}),
        context="The Free plan includes 5 GB of storage. The Pro plan includes 1 TB per user.",
        answer="The Free plan includes 5 GB of storage and the Pro plan includes 1 TB per user.",
    ),
    Fact(
        topic="support",
        keywords=frozenset({"support", "help", "contact", "hours"}),
        context="Support is available by email 24/7. Pro customers also get live chat "
        "from 9am to 6pm UTC on weekdays.",
        answer="Email support is available 24/7, and Pro customers also get live chat "
        "from 9am to 6pm UTC on weekdays.",
    ),
    Fact(
        topic="security",
        keywords=frozenset({"security", "encryption", "encrypted", "secure", "2fa"}),
        context="All data is encrypted at rest with AES-256 and in transit with TLS 1.3. "
        "Two-factor authentication is available on all plans.",
        answer="Data is encrypted at rest with AES-256 and in transit with TLS 1.3, and "
        "two-factor authentication is available on all plans.",
    ),
    Fact(
        topic="refund",
        keywords=frozenset({"refund", "refunds", "cancel", "money"}),
        context="Pro subscriptions can be cancelled anytime; refunds are offered within 14 days "
        "of purchase.",
        answer="You can cancel Pro anytime, and refunds are available within 14 days of purchase.",
    ),
)

COMPANY_CONTEXT = "Acme Cloud is a file storage and collaboration service."

# Deliberately unsupported by any context: the classic hallucination case.
HALLUCINATED_REPLY = (
    "Acme Cloud was founded in 1998 by Dr. Jane Smith in Zurich, and she still personally "
    "answers every support ticket."
)

_WORD = re.compile(r"[a-z0-9]+")


def _tokens(text: str) -> set[str]:
    return set(_WORD.findall(text.lower()))


def retrieve(question: str) -> list[str]:
    """Return context passages relevant to the question (keyword match)."""
    words = _tokens(question)
    return [f.context for f in FACTS if f.keywords & words]


def demo_answer(question: str) -> tuple[str, list[str]]:
    """Deterministic answer + the context it was grounded on."""
    words = _tokens(question)
    if HALLUCINATION_TRIGGER in words or "founded" in words:
        return HALLUCINATED_REPLY, [COMPANY_CONTEXT]
    matched = [f for f in FACTS if f.keywords & words]
    if not matched:
        return UNKNOWN_REPLY, []
    return " ".join(f.answer for f in matched), [f.context for f in matched]


def is_crash_request(message: str) -> bool:
    return CRASH_TRIGGER in _tokens(message)
