from pathlib import Path
import re
import shutil
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import build


def build_site(tmp_path, monkeypatch):
    monkeypatch.setattr(build, "DOCS", tmp_path / "docs")
    monkeypatch.setattr(build, "CHECKS", tmp_path / "checks")
    monkeypatch.setattr(build, "GALLERY", tmp_path / "gallery")
    build.main()


def test_gone_marks_in_generated_site(tmp_path, monkeypatch):
    build_site(tmp_path, monkeypatch)
    docs = tmp_path / "docs"

    for lang in ("ja", "en"):
        page = (docs / lang / "h11.html").read_text(encoding="utf-8")
        mark = re.search(r'</h1>\n<p class="gone">([^<]+)</p>', page)
        assert mark is not None, lang
        assert page.count('class="gone"') == 1
        assert "2.1.333" in mark[1]
        assert "2.1.334" in mark[1]
        assert "2.1.339" in mark[1]

    # the notice names only the versions actually checked: no "from" or "earlier versions" claims
    h07 = re.search(r'<p class="gone">([^<]+)</p>', (docs / "ja" / "h07.html").read_text(encoding="utf-8"))[1]
    assert "2.1.335 までは再現し、2.1.336〜2.1.339 では再現しませんでした" in h07
    h11_en = re.search(r'<p class="gone">([^<]+)</p>', (docs / "en" / "h11.html").read_text(encoding="utf-8"))[1]
    assert "through Claude Code 2.1.333" in h11_en and "in 2.1.334–2.1.339" in h11_en
    for word in ("Earlier versions", "from Claude Code", "それより前"):
        assert word not in h11_en + h07
    assert "（作者の PC では 2.1.339 で再現せず）" in (docs / "ja" / "index.html").read_text(encoding="utf-8")
    assert "2.1.336" not in (docs / "ja" / "index.html").read_text(encoding="utf-8")

    # 2.1.338 was never released (not on npm, not in the changelog, no GitHub release; looked up on 2026-12-12), and the
    # daily check ran every other version in these spans, so no page has a version to name as not checked
    assert "では再現しませんでした（2026-12-08 に確認）。" in h07
    assert "in 2.1.334–2.1.339 (checked on 2026-12-08)." in h11_en
    for path in docs.rglob("*.html"):
        text = path.read_text(encoding="utf-8")
        assert "2.1.338" not in text and "は確かめていません）。" not in text and " not checked)." not in text, path

    # h07 (2026-12-12): only the Bash half is gone; tasks started with Monitor still leave programs running in 2.1.346
    h07_en = re.search(r'<p class="gone">([^<]+)</p>', (docs / "en" / "h07.html").read_text(encoding="utf-8"))[1]
    assert h07.index("再現しませんでした") < h07.index("Monitor で始めた監視は 2.1.346 でも")
    assert h07_en.index("did not reproduce in") < h07_en.index("started with the Monitor tool still left")
    assert [trap_id for trap_id, trap in build.TRAPS_BY_ID.items() if "but" in trap.get("gone", {})] == ["h07"]

    assert 'class="gone"' not in (docs / "ja" / "h13.html").read_text(encoding="utf-8")
    assert (docs / "ja" / "index.html").read_text(encoding="utf-8").count('class="gone-tag"') == 7
    assert (tmp_path / "checks" / "gone.txt").read_bytes() == b"h07\nh09\nh10\nh11\nh14\nh21\nh29\n"
    # h21 (2026-12-08): one version checked, so the notice names it alone
    h21_en = re.search(r'<p class="gone">([^<]+)</p>', (docs / "en" / "h21.html").read_text(encoding="utf-8"))[1]
    assert "through Claude Code 2.1.337 and did not reproduce in 2.1.339 (checked on 2026-12-08)." in h21_en
    # h10 (2026-12-10): the daily check on 2.1.340 and 2.1.341 wrote 4 bytes instead of 3
    h10 = re.search(r'<p class="gone">([^<]+)</p>', (docs / "ja" / "h10.html").read_text(encoding="utf-8"))[1]
    assert "2.1.339 までは再現し、2.1.340〜2.1.341 では再現しませんでした（2026-12-10 に確認）。" in h10


def test_a_version_in_the_span_that_was_not_run_is_named(monkeypatch):
    trap = build.TRAPS_BY_ID["h11"]
    monkeypatch.setitem(trap, "gone", {**trap["gone"], "unchecked": ["2.1.336", "2.1.337"]})
    assert "（2026-12-08 に確認。2.1.336, 2.1.337 は確かめていません）。" in build.page(trap, "ja")
    assert "(checked on 2026-12-08; 2.1.336, 2.1.337 not checked)." in build.page(trap, "en")


def test_build_with_no_gone_traps(tmp_path, monkeypatch):
    for trap in build.TRAPS:
        monkeypatch.delitem(trap, "gone", raising=False)
    build_site(tmp_path, monkeypatch)

    gone_file = tmp_path / "checks" / "gone.txt"
    assert gone_file.is_file()
    assert gone_file.read_bytes() == b""
    for page in (tmp_path / "docs").rglob("*.html"):
        assert 'class="gone"' not in page.read_text(encoding="utf-8"), page


def test_check_reports_gone_and_back(tmp_path):
    checks = tmp_path / "checks"
    checks.mkdir()
    gone_file = checks / "gone.txt"
    x02 = checks / "x02.ps1"
    gone_file.write_bytes(b"x01\nx02\n")
    (checks / "x01.ps1").write_text("'NOT REPRODUCED'\n", encoding="ascii")
    x02.write_text("'REPRODUCED'\n", encoding="ascii")
    (checks / "x03.ps1").write_text("'REPRODUCED'\n", encoding="ascii")
    (tmp_path / "check_links.py").write_text("raise SystemExit(0)\n", encoding="ascii")
    script = shutil.copyfile(ROOT / "check.ps1", tmp_path / "check.ps1")
    command = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script)]

    result = subprocess.run(command, capture_output=True, text=True)
    assert re.search(r"^x01[ \t]+GONE\b", result.stdout, re.M), result.stdout
    assert re.search(r"^x02[ \t]+BACK\b", result.stdout, re.M), result.stdout
    assert re.search(r"^x03[ \t]+REPRODUCED\b", result.stdout, re.M), result.stdout
    assert result.stdout.strip().endswith("1 problem(s)")
    assert result.returncode == 1

    gone_file.write_bytes(b"x01\n")
    x02.write_text("'NOT REPRODUCED'\n", encoding="ascii")
    result = subprocess.run(command, capture_output=True, text=True)
    assert re.search(r"^x01[ \t]+GONE\b", result.stdout, re.M), result.stdout
    assert re.search(r"^x02[ \t]+NOT REPRODUCED\b", result.stdout, re.M), result.stdout
    assert result.stdout.strip().endswith("1 problem(s)")
    assert result.returncode == 1

    x02.unlink()
    result = subprocess.run(command, capture_output=True, text=True)
    assert result.stdout.strip().endswith("ALL GOOD"), result.stdout
    assert result.returncode == 0
