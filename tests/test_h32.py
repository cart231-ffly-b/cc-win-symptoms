from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import build

DOCS_URL = "https://code.claude.com/docs/en/memory#import-additional-files"
QUOTE = "To import a file whose path contains spaces, put a backslash before each space."
CLAUDE_MD = '"Project notes.`r`n`r`n@docs\\back.md`r`n`r`n@docs/fwd.md`r`n"'


def test_h32_imports_one_file_with_a_backslash_and_one_with_a_slash_and_quotes_one_docs_line(tmp_path, monkeypatch):
    monkeypatch.setattr(build, "DOCS", tmp_path / "docs")
    monkeypatch.setattr(build, "CHECKS", tmp_path / "checks")
    monkeypatch.setattr(build, "GALLERY", tmp_path / "gallery")
    build.main()

    check = (tmp_path / "checks" / "h32.ps1").read_text(encoding="utf-8")
    assert check.isascii()
    assert "--setting-sources 'project,local'" in check and "--max-turns 1" in check
    # the same CLAUDE.md imports one file with \ and one with /; the / one is the control
    assert "[IO.File]::WriteAllText((Join-Path $d 'CLAUDE.md'), " + CLAUDE_MD + ", $nb)" in check
    assert "$back = $ans.Contains('kiwi41'); $fwd = $ans.Contains('lime52')" in check
    assert check.count("'REPRODUCED'") == 1
    assert "elseif (-not $back) { 'REPRODUCED' }" in check
    for reason in ("CANNOT CHECK (claude -p failed",
                   "CANNOT CHECK (Claude did not answer in one turn without tools",
                   "CANNOT CHECK (the slash import did not load either"):
        at = check.index(reason)
        assert at < check.index("'REPRODUCED'") and at < check.index("'NOT REPRODUCED'"), reason

    for lang in ("ja", "en"):
        page = (tmp_path / "docs" / lang / "h32.html").read_text(encoding="utf-8")
        assert page.count(QUOTE) == 1, lang
        assert f'<a href="{DOCS_URL}">{DOCS_URL}</a>' in page, lang
        assert "2026-12-11" in page, lang
        assert "2.1.345" in page, lang
        assert "#115034" in page, lang
        assert "@docs/rules.md" in page, lang
        assert "Select-String -Pattern" in page, lang
        assert 'class="kit airbag"' not in page, lang
    assert "h32" not in build.HOOK_IDS
