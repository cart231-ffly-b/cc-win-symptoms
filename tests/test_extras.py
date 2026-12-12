"""The quiz (extras/quiz) and the Airbag demo (extras/airbag) are published with the site and linked from it."""
import hashlib
import html
import json
import sys
import types
import re

import build


def build_into(tmp_path, monkeypatch):
    docs = tmp_path / "docs"
    monkeypatch.setattr(build, "DOCS", docs)
    monkeypatch.setattr(build, "CHECKS", tmp_path / "checks")
    monkeypatch.setattr(build, "GALLERY", tmp_path / "gallery")
    build.main()
    return docs


def config(path):
    return json.loads(re.search(r"= (\{.*\});", path.read_text(encoding="utf-8"), re.S)[1])


def test_extras_are_copied_and_configured(tmp_path, monkeypatch):
    docs = build_into(tmp_path, monkeypatch)
    for name in ("quiz", "airbag"):
        sources = sorted(p.name for p in (build.EXTRAS / name).iterdir())
        assert "config.js" not in sources  # written by build.py only
        for source in sources:
            assert (docs / name / source).read_bytes() == (build.EXTRAS / name / source).read_bytes(), source
    quiz = config(docs / "quiz" / "config.js")
    assert quiz == {"siteUrl": build.BASE + "quiz/", "airbagUrl": build.AIRBAG_URL, "demoUrl": build.BASE + "airbag/",
                    "symptomsBase": build.BASE, "bookUrl": build.BOOK["url"]}
    assert config(docs / "airbag" / "config.js") == {"airbagUrl": build.AIRBAG_URL, "quizUrl": build.BASE + "quiz/"}


def test_every_symptom_page_and_index_links_to_the_quiz(tmp_path, monkeypatch):
    docs = build_into(tmp_path, monkeypatch)
    for lang, query in (("ja", "?lang=ja"), ("en", "?lang=en")):
        href = f'href="../quiz/index.html{query}"'
        for tr in build.TRAPS:
            page = (docs / lang / f"{tr['id']}.html").read_text(encoding="utf-8")
            assert href in re.search(r'<div class="next-steps">(.*?)</div>', page, re.S)[1], (lang, tr["id"])
        assert href in (docs / lang / "index.html").read_text(encoding="utf-8"), lang


def test_encoding_guide_links_the_paid_note_article_once(tmp_path, monkeypatch):
    docs = build_into(tmp_path, monkeypatch)
    href = f'href="{build.NOTE_EXCEL["url"]}"'
    pages = {path.relative_to(docs).as_posix(): path.read_text(encoding="utf-8") for path in docs.rglob("*.html")}
    assert [name for name, text in pages.items() if href in text] == ["ja/encoding-guide.html"]
    assert pages["ja/encoding-guide.html"].count(href) == 1
    assert "有料記事（980円）" in pages["ja/encoding-guide.html"]


def test_airbag_line_only_on_chosen_pages_and_kit_kept(tmp_path, monkeypatch):
    docs = build_into(tmp_path, monkeypatch)
    store = f'href="{build.AIRBAG_URL}"'
    ids = {tr["id"] for tr in build.TRAPS}
    assert set(build.AIRBAG_PAGES) <= ids
    for lang in ("ja", "en"):
        demo = f'href="../airbag/index.html?lang={lang}"'
        for trap_id in ids:
            page = (docs / lang / f"{trap_id}.html").read_text(encoding="utf-8")
            chosen = trap_id in build.AIRBAG_PAGES
            assert page.count(store) == (1 if chosen else 0), (lang, trap_id)
            assert page.count(demo) == (1 if chosen else 0), (lang, trap_id)
            if chosen:
                assert ("有料" if lang == "ja" else "paid") in page.split('class="kit airbag"', 1)[1].split("</div>", 1)[0]
            if lang == "en":
                assert 'href="https://payhip.com/b/bRnDJ"' in page, trap_id  # the cc-win-kit line stays


def test_rebuild_keeps_the_extras(tmp_path, monkeypatch):
    docs = build_into(tmp_path, monkeypatch)
    build.main()
    for path in build.EXTRA_PAGES:
        assert (docs / path).is_file(), path


def test_agent_win_doctor_page_is_copied_and_linked_from_both_indexes(tmp_path, monkeypatch):
    docs = build_into(tmp_path, monkeypatch)
    source = build.EXTRAS / "agent-win-doctor"
    names = sorted(p.name for p in source.iterdir() if p.is_file())  # a stray __pycache__ is not published
    assert "index.html" in names and "SHA256SUMS.txt" in names and "config.js" not in names
    for name in names:
        assert (docs / "agent-win-doctor" / name).read_bytes() == (source / name).read_bytes(), name
    for line in (source / "SHA256SUMS.txt").read_text(encoding="ascii").splitlines():
        sha, name = line.split("  ")
        assert hashlib.sha256((source / name).read_bytes()).hexdigest() == sha, name
        assert sha in (source / "index.html").read_text(encoding="utf-8"), name
    for lang in ("ja", "en"):
        assert 'href="../agent-win-doctor/index.html"' in (docs / lang / "index.html").read_text(encoding="utf-8"), lang


def published_doctor():
    # Run the file without importing it, so no __pycache__ is written into extras/ (build.py would copy it).
    path = build.EXTRAS / "agent-win-doctor" / "agent_win_doctor.py"
    module = types.ModuleType("agent_win_doctor_published")
    sys.modules[module.__name__] = module  # dataclasses look the module up while the file runs
    exec(compile(path.read_text(encoding="utf-8"), str(path), "exec"), module.__dict__)
    return module


def test_symptom_pages_link_the_doctor_rule_that_cites_them(tmp_path, monkeypatch):
    awd = published_doctor()
    cited = {r.url[len(awd.SYMPTOMS):-len(".html")]: r.id for r in awd.RULES.values() if r.url.startswith(awd.SYMPTOMS)}
    assert build.AWD_RULES == cited
    docs = build_into(tmp_path, monkeypatch)
    href = 'href="../agent-win-doctor/index.html"'
    for lang in ("ja", "en"):
        for tr in build.TRAPS:
            page = (docs / lang / f"{tr['id']}.html").read_text(encoding="utf-8")
            steps = re.search(r'<div class="next-steps">(.*?)</div>', page, re.S)[1]
            rule = build.AWD_RULES.get(tr["id"])
            assert (href in steps) == (rule is not None), (lang, tr["id"])
            assert page.count(href) == (1 if rule else 0), (lang, tr["id"])
            if rule:
                assert f"{rule}" in steps, (lang, tr["id"])


def test_team_page_is_copied_and_linked_from_the_chosen_japanese_pages_only(tmp_path, monkeypatch):
    docs = build_into(tmp_path, monkeypatch)
    source = build.EXTRAS / "team" / "index.html"
    assert (docs / "team" / "index.html").read_bytes() == source.read_bytes()
    link = 'href="../team/index.html"'
    assert link in (docs / "ja" / "index.html").read_text(encoding="utf-8")
    assert link not in (docs / "en" / "index.html").read_text(encoding="utf-8")
    for tr in build.TRAPS:
        ja = (docs / "ja" / f"{tr['id']}.html").read_text(encoding="utf-8")
        assert ja.count(link) == (1 if tr["id"] in build.TEAM_PAGES + build.TEAM_ALSO else 0), tr["id"]
        assert link not in (docs / "en" / f"{tr['id']}.html").read_text(encoding="utf-8"), tr["id"]
    # /team/ links to the same pages that link back, and they exist.
    linked = set(re.findall(r'href="\.\./ja/([a-z][0-9]+)\.html"', source.read_text(encoding="utf-8")))
    assert linked == set(build.TEAM_PAGES)
    for page_id in linked:
        assert (docs / "ja" / f"{page_id}.html").is_file(), page_id
    assert build.BASE + "team/index.html" in (docs / "sitemap.xml").read_text(encoding="utf-8")


def test_first_page_and_the_2_most_shown_pages_link_team_as_a_paid_page(tmp_path, monkeypatch):
    docs = build_into(tmp_path, monkeypatch)
    assert build.TEAM_ALSO == ("t01", "h11") and not set(build.TEAM_ALSO) & set(build.TEAM_PAGES)
    for path, href in (("index.html", "team/index.html"), ("ja/t01.html", "../team/index.html"),
                       ("ja/h11.html", "../team/index.html")):
        text = (docs / path).read_text(encoding="utf-8")
        labels = re.findall(rf'<a href="{re.escape(href)}"[^>]*>(.*?)</a>', text)
        assert labels == [build.TEAM_LABEL], path
        assert (docs / path).parent.joinpath(href).resolve() == (docs / "team" / "index.html").resolve()
    assert "有料" in build.TEAM_LABEL  # the reader knows before the click that a paid pack is ahead


def test_team_page_shows_the_pack_before_the_free_sample(tmp_path, monkeypatch):
    text = (build_into(tmp_path, monkeypatch) / "team" / "index.html").read_text(encoding="utf-8")
    heads = re.findall(r"<h2>(.*?)</h2>", text)
    assert heads.index("チームに配る前に確かめたい症状") + 1 == heads.index("パックの実物を、3つだけ")
    assert heads.index("パックの実物を、3つだけ") + 1 == heads.index("まず無料で: チーム共通チェックリスト")
    sample = {k: json.loads(html.unescape(re.search(rf'<pre id="sample-{k}">(.*?)</pre>', text, re.S)[1])) for k in ("before", "after")}
    hook = {k: v["hooks"]["PreToolUse"][0]["hooks"][0] for k, v in sample.items()}
    assert "onFailure" not in hook["before"] and "-Command C:\\hooks\\guard.ps1" in hook["before"]["command"]
    assert hook["after"]["onFailure"] == "block" and "-File C:/hooks/guard.ps1" in hook["after"]["command"]
    assert text.count("secret-guard: blocked.") == 4 and "止められません" in text
    # The price stays on Payhip (the free sample is the only amount here), and no real user folder is shown.
    assert re.findall(r"[0-9,]+ ?(?:米ドル|円)|[$][0-9]+", text) == ["0 米ドル"]
    assert not re.search(r"[A-Za-z]:[\\/]+Users[\\/]", text)


def test_hook_builder_is_copied_and_linked_from_its_pages(tmp_path, monkeypatch):
    docs = build_into(tmp_path, monkeypatch)
    source = build.EXTRAS / "hook-builder"
    names = sorted(p.name for p in source.iterdir() if p.is_file())
    assert names == ["builder.js", "index.html"]
    for name in names:
        assert (docs / "hook-builder" / name).read_bytes() == (source / name).read_bytes(), name
    assert '<script src="builder.js"></script>' in (source / "index.html").read_text(encoding="utf-8")
    for lang in ("ja", "en"):
        href = f'href="../hook-builder/index.html?lang={lang}"'
        assert (docs / lang / "index.html").read_text(encoding="utf-8").count(href) == 1, lang
        for tr in build.TRAPS:
            page = (docs / lang / f"{tr['id']}.html").read_text(encoding="utf-8")
            assert page.count(href) == (1 if tr["id"] in build.HB_PAGES else 0), (lang, tr["id"])
