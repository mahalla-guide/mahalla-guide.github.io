# -*- coding: utf-8 -*-
"""SEO item 10: /browse/ stays light, data loads from data/browse-index.json.

Static checks only (no generator execution): the browse HTML must not embed
the record list, the generated index must carry display/filter fields only
(no source fields, no status, no phone numbers), and every page generator
must emit the same main navigation.
"""
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8") as f:
        return f.read()


# 1) Browse HTML is light and embeds no record data.
browse_html = read("browse/index.html")
assert len(browse_html.encode("utf-8")) <= 150_000, "browse HTML over 150KB"
assert "BROWSE_DATA" not in browse_html
assert 'id="b-pager"' in browse_html
assert 'id="b-results"' in browse_html
for fid in ("b-q", "b-kind", "b-unit", "b-village", "b-coords",
            "b-sector", "b-phone", "b-whatsapp", "b-reset", "b-count"):
    assert f'id="{fid}"' in browse_html, fid
assert "noindex" in browse_html  # stays out of the sitemap

# 2) The generated index: display/filter fields only.
index = json.loads(read("data/browse-index.json"))
records = index["records"]
assert len(records) > 3000
allowed = {"id", "kind", "type", "name", "unit", "coords", "href",
           "parent_id", "phone", "whatsapp", "sector"}
for r in records:
    assert set(r) <= allowed, (r["id"], set(r) - allowed)
    assert r["href"].startswith("../"), r
    if r["kind"] == "business":
        # Booleans only: a displayed phone exists or not, never the number.
        assert isinstance(r["phone"], bool) and isinstance(r["whatsapp"], bool)
        assert isinstance(r["coords"], bool)
raw = read("data/browse-index.json")
for banned in ('"source', '"status"', '"verification', '"phone_consent"',
               '"sources"', '"osm_', '"overture', '"wikidata'):
    assert banned not in raw, banned

# 3) browse.js fetches the index and paginates by 50, keeping URL params.
js = read("assets/js/browse.js")
assert 'fetch("../data/browse-index.json")' in js
assert "PAGE_SIZE = 50" in js
for param in ("q", "unit", "village", "kind", "coords", "sector", "phone", "wa", "page"):
    assert re.search(r"\b" + param + r"\b", js), param
assert "BROWSE_DATA" not in js

# 4) The generator rebuilds the index and no longer inlines the data.
gen = read("scripts/build_pages.py")
assert '"browse-index.json"' in gen
assert "window.BROWSE_DATA" not in gen
assert '"coords": bool(r["location"].get("coordinates"))' in gen
assert 'r.get("phone_consent") is not False' in gen

# 5) One navigation everywhere (labels, in order).
labels = ["الرئيسية", "الأنشطة", "القرى", "الوحدات", "الخريطة",
          "تصفح وفلترة", "أضف نشاطك", "المقالات", "تواصل معنا"]
for rel in ("scripts/build_pages.py", "scripts/build_directory.py",
            "scripts/build_blog.py", "scripts/build_add.py",
            "scripts/build_site.py"):
    src = read(rel)
    nav = re.search(r'class="nav".*?</nav>', src, re.S)
    assert nav, rel
    found = re.findall(r'>([^<]+)</a>', nav.group(0))
    assert found == labels, (rel, found)

print("browse light OK:", len(records), "records,",
      len(browse_html.encode("utf-8")), "bytes HTML")
