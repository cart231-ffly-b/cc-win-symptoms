from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import build

URL = "https://note.com/sodateru_ai/n/nd25fd51f69f0"


def _page(trap_id, lang="ja"):
    tr = build.TRAPS_BY_ID[trap_id]
    return build.page(tr, lang)


def test_paid_box_is_hidden_until_the_publish_date(monkeypatch):
    monkeypatch.setattr(build, "PAID_NOTE", {"h31": (build.NOT_YET, URL)})
    monkeypatch.setattr(build, "TODAY", "2026-12-20")
    assert "class=\"kit paid\"" not in _page("h31")


def test_paid_box_shows_before_the_kit_box_once_and_only_in_japanese(monkeypatch):
    monkeypatch.setattr(build, "PAID_NOTE", {"h31": ("2026-12-20", URL)})
    monkeypatch.setattr(build, "TODAY", "2026-12-20")
    ja = _page("h31")
    assert ja.count('class="kit paid"') == 1
    assert ja.count(URL) == 1
    assert "症状と直し方は、このページで全部読めます。有料は道具です" in ja
    assert ja.index('class="kit paid"') < ja.index('<div class="kit">')
    assert 'class="kit paid"' not in _page("h31", "en")
    assert 'class="kit paid"' not in _page("h30")


def test_a_date_without_a_url_stops_the_build(monkeypatch):
    monkeypatch.setattr(build, "PAID_NOTE", {"h32": ("2026-12-20", None)})
    monkeypatch.setattr(build, "TODAY", "2026-12-20")
    with pytest.raises(AssertionError):
        _page("h32")


def test_every_real_entry_is_a_date_and_either_a_note_url_or_none():
    for trap_id, (day, url) in build.PAID_NOTE.items():
        assert trap_id in build.TRAPS_BY_ID
        assert len(day) == 10 and day[4] == "-" and day[7] == "-"
        assert url is None or url.startswith("https://note.com/sodateru_ai/n/")
        assert url or day == build.NOT_YET
