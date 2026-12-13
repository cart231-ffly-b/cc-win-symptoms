from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import build

DOCS_URL = "https://code.claude.com/docs/en/settings#fix-a-broken-settings-file"
QUOTE = "With the default text output format, stderr lists what didn&#x27;t load or was skipped:"


def test_h33_writes_the_same_deny_rule_with_doubled_and_single_backslashes_and_quotes_one_docs_line(tmp_path, monkeypatch):
    monkeypatch.setattr(build, "DOCS", tmp_path / "docs")
    monkeypatch.setattr(build, "CHECKS", tmp_path / "checks")
    monkeypatch.setattr(build, "GALLERY", tmp_path / "gallery")
    build.main()

    check = (tmp_path / "checks" / "h33.ps1").read_text(encoding="utf-8")
    assert check.isascii()
    assert "--setting-sources 'project,local'" in check and "--output-format stream-json" in check
    assert "--permission-mode acceptEdits" in check
    # the valid file doubles the backslashes, the broken one does not; everything else is the same
    assert "$p = 'C:\\\\Users\\\\me\\\\tools'; if ($k -eq 'bad') { $p = 'C:\\Users\\me\\tools' }" in check
    assert '{"permissions":{"deny":["Write"]},"env":{"TOOLS_DIR":"' in check
    # the control: in the valid file the deny rule takes Write away from the tools at start
    assert '"subtype":"init"' in check and "elseif ($o.offered -or $o.written)" in check
    assert check.count("'REPRODUCED'") == 1
    assert "elseif ($b.written) { 'REPRODUCED' }" in check
    for before in ("CANNOT CHECK (claude -p failed",
                   "CANNOT CHECK (the deny rule did not take Write away even in the valid file",
                   "elseif ($b.warned) { 'NOT REPRODUCED' }",
                   "CANNOT CHECK (Claude did not try the Write tool"):
        assert check.index(before) < check.index("'REPRODUCED'"), before

    for lang in ("ja", "en"):
        page = (tmp_path / "docs" / lang / "h33.html").read_text(encoding="utf-8")
        assert page.count(QUOTE) == 1, lang
        assert f'<a href="{DOCS_URL}">{DOCS_URL}</a>' in page, lang
        assert "2026-12-11" in page, lang
        assert "2.1.345" in page, lang
        assert "#115032" in page, lang
        assert "ConvertFrom-Json" in page and "C:/hooks/guard.ps1" in page, lang
        assert 'class="kit airbag"' not in page, lang
    assert "h33" not in build.HOOK_IDS
