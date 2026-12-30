# -*- coding: utf-8 -*-
"""Homepage map caption removed; Leaflet attribution stays inside map."""
import pathlib
ROOT=pathlib.Path(__file__).resolve().parents[1]
for rel in ("scripts/build_site.py","index.html"):
    text=(ROOT/rel).read_text(encoding="utf-8")
    assert "mapnote" not in text, rel
    assert "بمطابقة موثقة" not in text, rel
    assert "استكشف مواقع القرى والأنشطة على الخريطة." in text, rel
print("homepage map caption ok")
