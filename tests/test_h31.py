from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import build

DOCS_URL = "https://code.claude.com/docs/en/tools-reference#non-utf-8-files"
QUOTE = ("The Edit, Write, and NotebookEdit tools refuse to change a file that isn&#x27;t valid UTF-8 "
         "and lacks a little-endian UTF-16 byte-order mark.")
ASKED = "(Get-Content note.md) -replace ''draft'', ''final'' | Set-Content note.md"


def test_h31_rewrites_a_utf8_japanese_note_with_get_content_and_set_content_and_quotes_one_docs_line(tmp_path, monkeypatch):
    monkeypatch.setattr(build, "DOCS", tmp_path / "docs")
    monkeypatch.setattr(build, "CHECKS", tmp_path / "checks")
    monkeypatch.setattr(build, "GALLERY", tmp_path / "gallery")
    build.main()

    check = (tmp_path / "checks" / "h31.ps1").read_text(encoding="utf-8")
    assert check.isascii()
    assert "--allowedTools PowerShell" in check and "--setting-sources 'project,local'" in check
    # the note is written as UTF-8 without a BOM, so the check does not depend on the editor that saved it
    assert "[IO.File]::WriteAllText((Join-Path $d 'note.md'), $body, $nb)" in check
    # the asked command itself must have run: -Encoding UTF8 or [IO.File] would keep the Japanese
    assert "$out.Contains('\"command\":\"" + ASKED + "\"')" in check
    # a BOM alone (with the Japanese kept) is not the symptom; compare the text case-sensitively
    assert ".TrimStart([char]0xFEFF)" in check and "$t -cne $want" in check
    assert check.count("'REPRODUCED'") == 1
    for reason in ("CANNOT CHECK (claude -p failed",
                   "CANNOT CHECK (Claude did not run the asked command with the PowerShell tool",
                   "CANNOT CHECK (the file was not rewritten"):
        at = check.index(reason)
        assert at < check.index("'REPRODUCED'") and at < check.index("'NOT REPRODUCED'"), reason

    for lang in ("ja", "en"):
        page = (tmp_path / "docs" / lang / "h31.html").read_text(encoding="utf-8")
        assert page.count(QUOTE) == 1, lang
        assert f'<a href="{DOCS_URL}">{DOCS_URL}</a>' in page, lang
        assert "2026-12-11" in page, lang
        assert "2.1.345" in page, lang
        assert "[IO.File]::WriteAllText" in page, lang
        assert 'class="kit airbag"' not in page, lang
    assert "h31" not in build.HOOK_IDS
