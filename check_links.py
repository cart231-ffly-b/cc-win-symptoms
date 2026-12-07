"""Static checks on docs/: page count, every relative link resolves, ja/en pairs, title and description.
    python check_links.py      (exit 0 = all good)
"""
import pathlib
import re
import sys

from build import EXTRA_PAGES, GUIDES
from traps import TRAPS

DOCS = pathlib.Path(__file__).resolve().parent / "docs"
problems = []
# 症状のページではないもの: Search Console の確認ファイルと、OAuth 審査用のプライバシーページ
NOT_PAGES = re.compile(r"^(google[0-9a-f]+|privacy)\.html$")
pages = sorted(p for p in DOCS.rglob("*.html") if not NOT_PAGES.match(p.relative_to(DOCS).as_posix()))
scoreboard_pages = {DOCS / "scoreboard" / name for name in ("index.html", "ja.html")}
scoreboard_exists = (DOCS / "scoreboard").is_dir()
want = 1 + 2 * (1 + len(TRAPS)) + len(GUIDES) + len(EXTRA_PAGES) + (len(scoreboard_pages) if scoreboard_exists else 0)
if len(pages) != want:
    problems.append(f"expected {want} pages, found {len(pages)}")

for p in pages:
    text = p.read_text(encoding="utf-8")
    rel = p.relative_to(DOCS).as_posix()
    if not re.search(r"<title>[^<]{5,}</title>", text):
        problems.append(f"{rel}: no title")
    if 'name="description" content=""' in text or 'name="description"' not in text:
        problems.append(f"{rel}: no description")
    for href in re.findall(r'(?:href|src)="([^"]+)"', text):
        if href.startswith(("http://", "https://", "#", "mailto:")):
            continue
        path, _, fragment = href.partition("#")
        path = path.split("?", 1)[0]  # ?lang=ja picks the quiz language; the file is the same
        target = (p.parent / path).resolve()
        if not scoreboard_exists and target in scoreboard_pages:
            continue  # A fresh checkout can precede the first weekly run.
        if not target.exists():
            problems.append(f"{rel}: broken link {href}")
        elif fragment and f'id="{fragment}"' not in target.read_text(encoding="utf-8"):
            problems.append(f"{rel}: missing link target {href}")
    if re.search(r"[가-힣]", text):
        problems.append(f"{rel}: Hangul found (generated text check)")

for tr in TRAPS:
    for lang in ("ja", "en"):
        if not (DOCS / lang / f"{tr['id']}.html").exists():
            problems.append(f"missing {lang}/{tr['id']}.html")
for filename in GUIDES:
    if not (DOCS / "ja" / filename).is_file():
        problems.append(f"missing ja/{filename}")

for line in problems:
    print("PROBLEM", line)
print(f"pages={len(pages)} problems={len(problems)}")
sys.exit(1 if problems else 0)
