from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import build

DOCS_URL = "https://code.claude.com/docs/en/tools-reference#powershell-tool"
QUOTE = ("Match Bash|PowerShell in hooks that inspect shell commands; the PowerShell hook input section "
         "explains why matching Bash alone is not enough.")


def test_h26_compares_the_two_matchers_and_quotes_one_docs_sentence(tmp_path, monkeypatch):
    monkeypatch.setattr(build, "DOCS", tmp_path / "docs")
    monkeypatch.setattr(build, "CHECKS", tmp_path / "checks")
    monkeypatch.setattr(build, "GALLERY", tmp_path / "gallery")
    build.main()

    check = (tmp_path / "checks" / "h26.ps1").read_text(encoding="utf-8")
    # the same deny hook under both matchers, run through the PowerShell tool
    assert "foreach ($k in @('Bash', 'Bash|PowerShell'))" in check
    assert "--allowedTools PowerShell" in check
    assert check.count("'REPRODUCED'") == 1
    # if Claude picks another tool, the Bash-only hook runs and blocks: that must not read as NOT REPRODUCED
    no_ps = check.index("CANNOT CHECK (Claude did not use the PowerShell tool")
    assert no_ps < check.index("'REPRODUCED'") and no_ps < check.index("'NOT REPRODUCED'")

    for lang in ("ja", "en"):
        page = (tmp_path / "docs" / lang / "h26.html").read_text(encoding="utf-8")
        # one sentence from the docs, word for word, linked, with the day it was read
        assert page.count(QUOTE) == 1, lang
        assert f'<a href="{DOCS_URL}">{DOCS_URL}</a>' in page, lang
        assert "2026-12-11" in page, lang
        assert "2.1.345" in page, lang
        assert "../hook-builder/index.html?lang=" + lang in page, lang
        assert 'class="kit airbag"' in page, lang
    assert "h26" in dict(build.HOOK_GROUPS)["拒否が通らない"]
