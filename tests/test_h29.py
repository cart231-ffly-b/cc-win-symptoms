from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import build

DOCS_URL = "https://code.claude.com/docs/en/tools-reference#windows-encoding-and-exit-codes"
QUOTE = "Claude Code encodes text piped to a native command&#x27;s standard input as UTF-8"
BOM_HASH = "277c16148ebf58c48a93cd08dbf6fe5bd9be42f0"    # git hash-object of EF BB BF + abc + CRLF
PLAIN_HASH = "06d4b2cdfcc249c0479eed7c9b75792d805246bd"  # git hash-object of abc + CRLF


def test_h29_pipes_abc_to_git_in_the_powershell_tool_and_quotes_one_docs_line(tmp_path, monkeypatch):
    monkeypatch.setattr(build, "DOCS", tmp_path / "docs")
    monkeypatch.setattr(build, "CHECKS", tmp_path / "checks")
    monkeypatch.setattr(build, "GALLERY", tmp_path / "gallery")
    build.main()

    check = (tmp_path / "checks" / "h29.ps1").read_text(encoding="utf-8")
    assert check.isascii()
    assert "'abc' | git hash-object --stdin" in check
    assert "--allowedTools PowerShell" in check and "--setting-sources 'project,local'" in check
    assert f"$bom = '{BOM_HASH}'; $plain = '{PLAIN_HASH}'" in check
    # the asked command itself must have run: an extra encoding line in front would hide the BOM
    assert "$out.Contains('\"command\":\"''abc'' | git hash-object --stdin\"')" in check
    assert check.count("'REPRODUCED'") == 1
    # another tool (or no hash at all) must not read as a result
    for reason in ("CANNOT CHECK (git not found", "CANNOT CHECK (claude -p failed",
                   "CANNOT CHECK (Claude did not run the asked command with the PowerShell tool"):
        at = check.index(reason)
        assert at < check.index("'REPRODUCED'") and at < check.index("'NOT REPRODUCED'"), reason
    assert check.index("'NOT REPRODUCED'") < check.index("CANNOT CHECK (no hash in the output")

    for lang in ("ja", "en"):
        page = (tmp_path / "docs" / lang / "h29.html").read_text(encoding="utf-8")
        assert page.count(QUOTE) == 1, lang
        assert f'<a href="{DOCS_URL}">{DOCS_URL}</a>' in page, lang
        assert "2026-12-11" in page, lang
        assert "2.1.345" in page, lang
        assert "[Console]::InputEncoding = $nb; $OutputEncoding = $nb" in page, lang
        assert 'class="kit airbag"' not in page, lang
    assert "h29" not in build.HOOK_IDS
