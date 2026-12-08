import build


def test_h21_says_which_versions_let_the_write_through():
    # 2026-12-08: Claude Code 2.1.339 blocked the missing-.ps1 hook; up to 2.1.337 the write went through.
    tr = build.TRAPS_BY_ID["h21"]
    # the daily check reads checks/gone.txt: without the mark, NOT REPRODUCED on 2.1.339 would be reported as a problem
    assert tr["gone"] == {"until": "2.1.337", "since": "2.1.339", "checked": "2.1.339", "date": "2026-12-08"}
    for lang in ("ja", "en"):
        assert "2.1.339" in tr[lang]["why"], lang
        assert "2.1.339" in tr[lang]["result"], lang
        # search results and link cards must carry the version too
        assert "2.1.339" in build.symptom_description(tr, lang), lang


def test_gone_note_never_cuts_the_description():
    for tr in build.TRAPS:
        if "gone" not in tr:
            continue
        plain = {k: v for k, v in tr.items() if k != "gone"}
        for lang in ("ja", "en"):
            desc = build.symptom_description(tr, lang)
            base = build.symptom_description(plain, lang)
            note = build.gone_note(tr, lang)
            if note not in desc:
                assert desc == base, (tr["id"], lang, desc)  # no room: the description stays exactly as before
                continue
            # the note follows a whole sentence: the first sentence of the symptom, or the title
            d = tr[lang]
            title = d["title"] if d["title"].endswith(("。", ".")) else d["title"] + ("。" if lang == "ja" else ".")
            assert desc.split(note, 1)[0] in (next(build.sentence_parts(d["symptom"])), title), (tr["id"], lang, desc)
