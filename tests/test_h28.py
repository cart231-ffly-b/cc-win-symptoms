import html
from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import build

DOCS = ("https://code.claude.com/docs/en/permissions#powershell",
        "https://code.claude.com/docs/en/permissions#bash-rule-limits")
QUOTES = ("Common aliases are canonicalized before matching.", "isn't a security boundary around the program")


def test_h28_checks_one_alias_and_one_string_form_under_the_same_deny_rule(tmp_path, monkeypatch):
    monkeypatch.setattr(build, "DOCS", tmp_path / "docs")
    monkeypatch.setattr(build, "CHECKS", tmp_path / "checks")
    monkeypatch.setattr(build, "GALLERY", tmp_path / "gallery")
    build.main()

    check = (tmp_path / "checks" / "h28.ps1").read_text(encoding="utf-8")
    assert check.isascii()
    # one deny rule for the cmdlet, PowerShell commands allowed, user settings not read
    assert '{"permissions":{"deny":["PowerShell(Remove-Item *)"]}' in check
    assert "--allowedTools PowerShell" in check
    assert "--setting-sources 'project,local'" in check
    # the control (Remove-Item), an alias (rm) and the string form (Invoke-Expression), each on its own target.txt
    assert "'Remove-Item' = 'Remove-Item target.txt'" in check
    assert "'rm' = 'rm target.txt'" in check
    assert "'Invoke-Expression' = 'Invoke-Expression ''Remove-Item target.txt'''" in check
    # the prompt is single-quoted, so nothing in it is expanded by PowerShell
    assert "$ask = 'You must use the PowerShell tool." in check
    # the env var that turns the tool on is set for the run and put back
    assert "$keep = $env:CLAUDE_CODE_USE_POWERSHELL_TOOL" in check
    assert "$env:CLAUDE_CODE_USE_POWERSHELL_TOOL = $keep" in check
    assert check.count("'REPRODUCED'") == 1
    # a failed run, no PowerShell tool call, or a deny rule that does not stop Remove-Item must not read as a result
    # a run counts only when the PowerShell tool ran exactly the asked command
    assert "[regex]::Escape($cmds[$k])" in check
    for reason in ("CANNOT CHECK (claude -p failed", "CANNOT CHECK (Claude did not run the asked command",
                   "CANNOT CHECK (the deny rule did not stop Remove-Item"):
        at = check.index(reason)
        assert at < check.index("'REPRODUCED'") and at < check.index("'NOT REPRODUCED'"), reason

    for lang in ("ja", "en"):
        page = (tmp_path / "docs" / lang / "h28.html").read_text(encoding="utf-8")
        for quote in QUOTES:
            assert page.count(html.escape(quote)) == 1, (lang, quote)
        for url in DOCS:
            assert f'<a href="{url}">{url}</a>' in page, (lang, url)
        assert "2026-12-11" in page, lang
        assert "2.1.345" in page, lang
        assert "PowerShell(Invoke-Expression *)" in page, lang
        assert 'class="kit airbag"' not in page, lang
    assert "h28" not in build.HOOK_IDS
