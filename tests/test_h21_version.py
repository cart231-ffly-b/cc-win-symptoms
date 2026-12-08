import build


def test_h21_says_which_versions_let_the_write_through():
    # 2026-12-08: Claude Code 2.1.339 blocked the missing-.ps1 hook; up to 2.1.337 the write went through.
    tr = build.TRAPS_BY_ID["h21"]
    for lang in ("ja", "en"):
        assert "2.1.337" in tr[lang]["title"], lang
        assert "2.1.339" in tr[lang]["symptom"], lang
        assert "2.1.339" in tr[lang]["result"], lang
        # search results and link cards must carry the version too
        assert "2.1.337" in build.symptom_description(tr, lang), lang
