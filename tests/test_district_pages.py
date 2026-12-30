# -*- coding: utf-8 -*-
"""District pages (حي أول / حي ثانٍ): additive only.

City activities already assigned a district_id get a district page listing
them; village records keep their village page and are not pulled in, and no
record is reassigned. Homepage city section links both districts.
"""
import json, os, re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def read(p):
    return open(os.path.join(ROOT, p), encoding="utf-8").read()

records = json.load(open(os.path.join(ROOT, "data/businesses/records.json"), encoding="utf-8"))["records"]
city_by_district = {}
for r in records:
    loc = r["location"]
    if loc.get("area_type") == "city" and loc.get("district_id"):
        city_by_district.setdefault(loc["district_id"], []).append(r["id"])

for did, name in (("n001", "حي أول"), ("n002", "حي ثانٍ")):
    page = read(f"district/{did}/index.html")
    assert name in page, did
    listed = re.findall(r'href="\.\./\.\./business/(b\d+)/"', page)
    assert sorted(listed) == sorted(city_by_district[did]), (did, len(listed), len(city_by_district[did]))
    assert 'name="robots" content="noindex' not in page, did

home = read("index.html")
for did in ("n001", "n002"):
    assert f'href="district/{did}/"' in home, did
    assert f"({len(city_by_district[did])} نشاطاً)" in home, did

sitemap = read("sitemap.xml")
assert "https://www.daleelelmahalla.com/district/n001/" in sitemap
assert "https://www.daleelelmahalla.com/district/n002/" in sitemap
assert "https://www.daleelelmahalla.com/add/" in sitemap

idx = json.load(open(os.path.join(ROOT, "data/search-index.json"), encoding="utf-8"))["records"]
assert {r["href"] for r in idx if r["type"] == "district"} == {"district/n001/", "district/n002/"}
assert 'district: "حي"' in read("assets/js/search.js")

# Generators carry the change so rebuilds keep it; business area row links
# to the district page for city records assigned to a district.
assert "BIZ_BY_DISTRICT" in read("scripts/build_pages.py")
assert 'href="district/n001/"' in read("scripts/build_site.py")
assert "../../district/" in read("scripts/build_directory.py")

print("district pages ok:", {k: len(v) for k, v in city_by_district.items()})
