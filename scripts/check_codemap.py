"""Validates the code-map links in skills and QA docs, so `file:line` pointers never go stale.

A code-map link names a symbol and where it lives:

    [`ChatRequest`](../../../apps/demo-app/backend/app/models.py#L13-L23)

The check passes when the file exists, the line range is inside the file, and the symbol
(the backticked link text) appears on the range's first line. `--fix` moves the range to
where the symbol is defined now, keeping the range length.

Usage:
    uv run python scripts/check_codemap.py          # check (CI / make lint)
    uv run python scripts/check_codemap.py --fix    # repair line numbers after a refactor
"""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SCAN = [".claude/skills", ".claude/agents", "docs/qa"]
FENCE = re.compile(r"^```.*?^```", re.S | re.M)  # example links in code blocks are not checked
LINK = re.compile(r"\[`(?P<symbol>[^`]+)`\]\((?P<path>[^)#\s]+)#L(?P<start>\d+)(?:-L(?P<end>\d+))?\)")
DEFINITION = (
    r"(?:def|class|function|const|let|interface|type|async function|async def)\s+{sym}\b"
    r"|^\s*(?:export\s+)?(?:async\s+)?{sym}\s*[(:=]"
    r"|test(?:\.describe)?\(\s*[\"']{sym}[\"']"
    r"|^\s*[\"']?{sym}[\"']?\s*[:=]"
)


@dataclass
class Link:
    doc: Path
    symbol: str
    target: Path
    start: int
    end: int
    raw: str

    def label(self) -> str:
        return f"{self.doc.relative_to(REPO_ROOT)}: [{self.symbol}] → {self.target_rel()}#L{self.start}"

    def target_rel(self) -> str:
        try:
            return str(self.target.relative_to(REPO_ROOT))
        except ValueError:
            return str(self.target)


def find_links(doc: Path) -> list[Link]:
    links = []
    for m in LINK.finditer(FENCE.sub("", doc.read_text(encoding="utf-8"))):
        if m["path"].startswith("http"):
            continue
        start = int(m["start"])
        end = int(m["end"] or start)
        links.append(Link(doc, m["symbol"], (doc.parent / m["path"]).resolve(), start, end, m.group(0)))
    return links


def locate(symbol: str, lines: list[str]) -> int | None:
    """1-based line of the symbol's definition, else its first occurrence."""
    pattern = re.compile(DEFINITION.format(sym=re.escape(symbol)))
    for i, line in enumerate(lines, 1):
        if pattern.search(line):
            return i
    for i, line in enumerate(lines, 1):
        if symbol in line:
            return i
    return None


def problem(link: Link) -> str | None:
    if not link.target.is_file():
        return "file not found"
    lines = link.target.read_text(encoding="utf-8").splitlines()
    if link.end < link.start or link.end > len(lines):
        return f"range L{link.start}-L{link.end} outside file ({len(lines)} lines)"
    if link.symbol not in lines[link.start - 1]:
        return f"symbol not on line {link.start}"
    return None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--fix", action="store_true", help="rewrite stale line numbers in place")
    args = parser.parse_args(argv)

    docs = [p for d in SCAN for p in sorted((REPO_ROOT / d).rglob("*.md")) if (REPO_ROOT / d).exists()]
    total, failures, fixed = 0, [], 0
    for doc in docs:
        text = doc.read_text(encoding="utf-8")
        for link in find_links(doc):
            total += 1
            issue = problem(link)
            if not issue:
                continue
            new_start = (
                locate(link.symbol, link.target.read_text().splitlines()) if link.target.is_file() else None
            )
            if args.fix and new_start:
                new_end = new_start + (link.end - link.start)
                suffix = f"#L{new_start}" + (f"-L{new_end}" if link.end != link.start else "")
                text = text.replace(link.raw, re.sub(r"#L\d+(?:-L\d+)?\)$", suffix + ")", link.raw), 1)
                fixed += 1
            else:
                hint = f" (now at L{new_start}: run with --fix)" if new_start else ""
                failures.append(f"  ✗ {link.label()}: {issue}{hint}")
        if args.fix and text != doc.read_text(encoding="utf-8"):
            doc.write_text(text, encoding="utf-8")

    print(
        f"code-map: {total} links checked in {len(docs)} docs"
        + (f", {fixed} fixed" if args.fix else "")
        + (f", {len(failures)} broken" if failures else ", all valid")
    )
    print("\n".join(failures)) if failures else None
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
