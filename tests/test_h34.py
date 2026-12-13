from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import build

DOCS_URL = "https://code.claude.com/docs/en/hooks#stop-decision-control"
QUOTE = "When Claude returns structured output that matches your JSON schema, the turn ends. Your Stop hook runs, but it can&#x27;t keep Claude working."


def test_h34_runs_one_blocking_stop_hook_with_and_without_json_schema_and_quotes_one_docs_line(tmp_path, monkeypatch):
    monkeypatch.setattr(build, "DOCS", tmp_path / "docs")
    monkeypatch.setattr(build, "CHECKS", tmp_path / "checks")
    monkeypatch.setattr(build, "GALLERY", tmp_path / "gallery")
    build.main()

    check = (tmp_path / "checks" / "h34.ps1").read_text(encoding="utf-8")
    assert check.isascii()
    # the same hook and the same question; the only difference is --json-schema (and stream-json to see the order)
    assert check.count("claude -p --model sonnet --setting-sources 'project,local' --strict-mcp-config --max-turns 4") == 2
    assert "--output-format stream-json --verbose --json-schema $schema" in check
    assert '{"hooks":{"Stop":[{"hooks":[{"type":"command","command":"HOOK"}]}]}}' in check
    # the hook blocks with exit code 2 on its first run only
    assert "if ($c -gt 1) { exit 0 }" in check and "exit 2'" in check
    assert check.count("'REPRODUCED'") == 1
    for before in ("CANNOT CHECK (claude -p failed",
                   "CANNOT CHECK (the Stop hook did not keep Claude working even without --json-schema)",
                   "elseif ($s.first) { 'CANNOT CHECK (Claude answered in plain text before calling StructuredOutput",
                   "-or $s.kiwi) { 'NOT REPRODUCED' }",
                   "CANNOT CHECK (no structured_output came back"):
        assert check.index(before) < check.index("'REPRODUCED'"), before

    for lang in ("ja", "en"):
        page = (tmp_path / "docs" / lang / "h34.html").read_text(encoding="utf-8")
        assert page.count(QUOTE) == 1, lang
        assert f'<a href="{DOCS_URL}">{DOCS_URL}</a>' in page, lang
        assert "2026-12-11" in page, lang
        assert "2.1.345" in page, lang
        assert "#116350" in page, lang
        assert "--resume" in page and "structured_output" in page, lang
        assert 'class="kit airbag"' not in page, lang
    assert "h34" not in build.HOOK_IDS
