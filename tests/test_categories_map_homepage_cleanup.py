# -*- coding: utf-8 -*-
"""2027-01-02 cleanup: category count padding, /map/ intro, homepage village line."""
import pathlib
ROOT = pathlib.Path(__file__).resolve().parent.parent
css = (ROOT / "assets/css/style.css").read_text(encoding="utf-8")
assert ".unit>p{margin:0;padding:12px 16px}" in css
for rel in ("scripts/build_site.py", "index.html"):
    text = (ROOT / rel).read_text(encoding="utf-8")
    assert "التفاصيل والمصادر في صفحات القرى" not in text, rel
assert "16 وحدة محلية، 58 قرية مسماة." in (ROOT / "index.html").read_text(encoding="utf-8")
for rel in ("scripts/build_pages.py", "map/index.html"):
    text = (ROOT / rel).read_text(encoding="utf-8")
    # only the /map/ block in the generator; other pages reported separately
    block = text.split("# ---------- /map/ dedicated page ----------", 1)[-1] if rel.startswith("scripts") else text
    assert "استكشف مواقع القرى والأنشطة على الخريطة." in block, rel
    assert "Wikidata" not in block, rel
    assert "mapnote" not in block, rel
    assert "OpenStreetMap contributors" in block, rel  # required in-map attribution
print("test_categories_map_homepage_cleanup: OK")
