from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import build

DOCS_URL = "https://code.claude.com/docs/en/tools-reference#windows-encoding-and-exit-codes"
QUOTE = "Redirection with &gt; and &gt;&gt; writes UTF-8 files on PowerShell 5.1"


def test_h30_writes_app_txt_with_redirection_in_the_powershell_tool_and_quotes_one_docs_line(tmp_path, monkeypatch):
    monkeypatch.setattr(build, "DOCS", tmp_path / "docs")
    monkeypatch.setattr(build, "CHECKS", tmp_path / "checks")
    monkeypatch.setattr(build, "GALLERY", tmp_path / "gallery")
    build.main()

    check = (tmp_path / "checks" / "h30.ps1").read_text(encoding="utf-8")
    assert check.isascii()
    assert "$cmd = \"'APP_MODE=prod', 'APP_PORT=8080' > app.txt\"" in check
    assert "--allowedTools PowerShell" in check and "--setting-sources 'project,local'" in check
    # the asked command itself must have run: a BOM-free rewrite (Set-Content, WriteAllText) would hide the BOM
    assert "$out.Contains('\"command\":\"' + $cmd.Replace('\"', '\\\"') + '\"')" in check
    assert "$head -eq 'efbbbf'" in check
    assert check.count("'REPRODUCED'") == 1
    for reason in ("CANNOT CHECK (claude -p failed",
                   "CANNOT CHECK (Claude did not run the asked command with the PowerShell tool",
                   "CANNOT CHECK (app.txt was not written"):
        at = check.index(reason)
        assert at < check.index("'REPRODUCED'") and at < check.index("'NOT REPRODUCED'"), reason

    for lang in ("ja", "en"):
        page = (tmp_path / "docs" / lang / "h30.html").read_text(encoding="utf-8")
        assert page.count(QUOTE) == 1, lang
        assert f'<a href="{DOCS_URL}">{DOCS_URL}</a>' in page, lang
        assert "2026-12-11" in page, lang
        assert "2.1.345" in page, lang
        assert "[IO.File]::WriteAllText" in page, lang
        assert 'class="kit airbag"' not in page, lang
    assert "h30" not in build.HOOK_IDS
