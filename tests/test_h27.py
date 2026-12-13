from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import build

DOCS_URL = "https://code.claude.com/docs/en/tools-reference#bash-deny-rules-also-turn-off-the-powershell-tool"
QUOTE = ("Without one of these, a scoped Bash deny rule leaves the Bash tool available, and Claude Code turns "
         "PowerShell off without a warning.")


def test_h27_reads_the_tool_list_and_quotes_one_docs_sentence(tmp_path, monkeypatch):
    monkeypatch.setattr(build, "DOCS", tmp_path / "docs")
    monkeypatch.setattr(build, "CHECKS", tmp_path / "checks")
    monkeypatch.setattr(build, "GALLERY", tmp_path / "gallery")
    build.main()

    check = (tmp_path / "checks" / "h27.ps1").read_text(encoding="utf-8")
    assert check.isascii()
    # the same Bash deny rule, alone and next to one PowerShell rule; the tool list comes from the init event
    assert '"deny":["Bash(git push *)"]}}' in check
    assert '"ask":["PowerShell(Remove-Item *)"]' in check
    assert "--setting-sources 'project,local'" in check
    assert '"subtype":"init"' in check and '"tools":' in check
    # an env var that forces the tool on or off would decide the result, so it is cleared and put back
    assert "$keep = $env:CLAUDE_CODE_USE_POWERSHELL_TOOL" in check
    assert "$env:CLAUDE_CODE_USE_POWERSHELL_TOOL = $keep" in check
    assert check.count("'REPRODUCED'") == 1
    # no Bash tool (no Git Bash) or no PowerShell tool even with a PowerShell rule must not read as a result
    for reason in ("CANNOT CHECK (claude -p failed", "CANNOT CHECK (no tool list", "CANNOT CHECK (no Bash tool",
                   "CANNOT CHECK (the PowerShell tool is off even with a PowerShell rule"):
        at = check.index(reason)
        assert at < check.index("'REPRODUCED'") and at < check.index("'NOT REPRODUCED'"), reason

    for lang in ("ja", "en"):
        page = (tmp_path / "docs" / lang / "h27.html").read_text(encoding="utf-8")
        # one sentence from the docs, word for word, linked, with the day it was read
        assert page.count(QUOTE) == 1, lang
        assert f'<a href="{DOCS_URL}">{DOCS_URL}</a>' in page, lang
        assert "2026-12-11" in page, lang
        assert "2.1.345" in page, lang
        assert "PowerShell(git push *)" in page, lang
        assert 'class="kit airbag"' not in page, lang
    assert "h27" not in build.HOOK_IDS
