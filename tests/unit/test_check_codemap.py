from pathlib import Path

import pytest

from scripts import check_codemap as cm


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    (tmp_path / "src").mkdir()
    (tmp_path / "src/mod.py").write_text("import os\n\n\ndef target():\n    return 1\n")
    (tmp_path / "docs/qa").mkdir(parents=True)
    monkeypatch.setattr(cm, "REPO_ROOT", tmp_path)
    return tmp_path


def write_doc(repo: Path, line: str) -> Path:
    doc = repo / "docs/qa/map.md"
    doc.write_text(f"See {line} for details.\n")
    return doc


def test_valid_link_passes(repo: Path) -> None:
    write_doc(repo, "[`target`](../../src/mod.py#L4-L5)")
    assert cm.main([]) == 0


def test_stale_line_fails_and_fix_repairs_it(repo: Path) -> None:
    doc = write_doc(repo, "[`target`](../../src/mod.py#L1-L2)")
    assert cm.main([]) == 1
    assert cm.main(["--fix"]) == 0
    assert "#L4-L5)" in doc.read_text()
    assert cm.main([]) == 0


def test_missing_file_and_out_of_range_fail(repo: Path) -> None:
    write_doc(repo, "[`target`](../../src/nope.py#L1) and [`target`](../../src/mod.py#L99)")
    assert cm.main([]) == 1


def test_repository_codemap_is_valid() -> None:
    assert cm.main([]) == 0


def test_links_inside_code_fences_are_examples_not_checked(repo: Path) -> None:
    write_doc(repo, "\n```markdown\n[`target`](../../src/example.py#L1)\n```\n")
    assert cm.main([]) == 0
