# -*- coding: utf-8 -*-
"""Offline tests for scripts/daily_source_update.py (no network, no secrets).

Run: python3 tests/test_daily_source_update.py
Covers: new POI proposal payload, already-in-directory, already-proposed,
name duplicate, unmapped/unnamed skipped, out-of-scope, changed record
(report only), missing-from-extract (report only), and the per-run cap.
"""
import importlib.util, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
spec = importlib.util.spec_from_file_location(
    "daily_source_update", os.path.join(ROOT, "scripts", "daily_source_update.py"))
dsu = importlib.util.module_from_spec(spec)
spec.loader.exec_module(dsu)

ANCHORS = [("مدينة المحلة الكبرى", 30.9685, 31.1636, "city", None),
           ("بلقينا", 30.9300, 31.1500, "village", "v016")]
SUB_NAMES = {"pharmacies": "الصيدليات", "restaurants": "المطاعم"}


def el(type_, id_, lat, lon, **tags):
    return {"type": type_, "id": id_, "lat": lat, "lon": lon, "tags": tags}


FIXTURE = {"elements": [
    # new pharmacy near city, with public OSM phone + address
    el("node", 1, 30.9700, 31.1650, name="صيدلية النور", amenity="pharmacy",
       phone="+20 40 1234567", **{"addr:street": "شارع البحر"}),
    # new fuel station near village, no subcategory, no phone
    el("way", 2, 30.9310, 31.1510, name="محطة وقود السلام", amenity="fuel"),
    # already in directory, phone changed in OSM
    el("node", 3, 30.9690, 31.1640, name="مطعم الأصيل", amenity="restaurant",
       phone="01000000000"),
    # already proposed in a previous run
    el("node", 4, 30.9710, 31.1660, name="كافيه الزهراء", amenity="cafe"),
    # name duplicate of an Overture record (no osm_element)
    el("node", 5, 30.9720, 31.1670, name="سوبر ماركت المدينة", shop="supermarket"),
    # unmapped kind
    el("node", 6, 30.9700, 31.1650, name="محل خياطة", shop="tailor"),
    # unnamed
    el("node", 7, 30.9700, 31.1650, amenity="pharmacy"),
    # out of scope (>6 km from every anchor)
    el("node", 8, 31.2000, 31.4000, name="صيدلية بعيدة", amenity="pharmacy"),
]}

RECORDS = [
    {"id": "b00003", "name_ar": "مطعم الأصيل", "osm_element": "node/3",
     "osm_kind": "amenity=restaurant", "contact": {"phone": "01111111111"}},
    {"id": "b01000", "name_ar": "سوبر ماركت المدينة", "contact": {"phone": None}},
    {"id": "b00009", "name_ar": "سجل اختفى", "osm_element": "node/99",
     "osm_kind": "amenity=cafe", "contact": {"phone": None}},
]
EXISTING_REQUESTS = [
    {"request_no": "MG-20261220-ABCDE", "status": "مرفوض", "source": "daily_osm",
     "payload": {dsu.OSM_ELEMENT_KEY: "node/4"}},
]


def run(cap=20):
    pois, skipped = dsu.parse_overpass(FIXTURE)
    report, proposals = dsu.classify(pois, RECORDS, [], EXISTING_REQUESTS,
                                     ANCHORS, cap, "2026-12-25", SUB_NAMES)
    return pois, skipped, report, proposals


def main():
    pois, skipped, report, proposals = run()
    assert skipped == {"unnamed": 1, "unmapped": 1, "no_coords": 0}, skipped
    assert report["fetched"] == 6, report
    assert report["already_in_directory"] == 1, report
    assert report["already_proposed"] == 1, report
    assert report["out_of_scope"] == 1, report
    assert len(report["possible_duplicates"]) == 1, report
    assert report["possible_duplicates"][0]["matches_id"] == "b01000"
    assert report["new_candidates"] == 2, report
    assert report["remainder_over_cap"] == 0

    # changed + missing are report-only
    assert len(report["changed"]) == 1 and "phone" in report["changed"][0]["changes"]
    assert [m["id"] for m in report["missing_from_extract"]] == ["b00009"]

    by_element = {p["payload"][dsu.OSM_ELEMENT_KEY]: p for p in proposals}
    assert set(by_element) == {"node/1", "way/2"}, by_element

    pharm = by_element["node/1"]
    assert pharm["status"] == "جديد" and pharm["source"] == "daily_osm"
    assert pharm["request_no"].startswith("MG-20261225-")
    pl = pharm["payload"]
    assert pl["اسم النشاط"] == "صيدلية النور"
    assert pl["القطاع"] == "health-medical" and pl["التخصص"] == "الصيدليات"
    assert pl["المنطقة"] == "city-mahalla"
    assert pl["العنوان بالتفصيل"] == "شارع البحر"
    assert pl["رقم هاتف النشاط"] == "+20 40 1234567"
    assert pl["موافقة نشر رقم الهاتف"] == "نعم" and "ملاحظة مصدر الهاتف" in pl
    assert pl["رابط OpenStreetMap"] == "https://www.openstreetmap.org/node/1"
    assert pl["تاريخ الاستخراج"] == "2026-12-25"
    assert len(pl["وصف مختصر للنشاط"]) >= 20

    fuel = by_element["way/2"]["payload"]
    assert fuel["القطاع"] == "automotive-transport"
    assert fuel["التخصص"] == "أخرى" and "amenity=fuel" in fuel["اكتب التخصص"]
    assert fuel["المنطقة"] == "v016"
    assert "رقم هاتف النشاط" not in fuel and fuel["موافقة نشر رقم الهاتف"] == "لا"
    assert "لا عنوان مفصل" in fuel["العنوان بالتفصيل"]

    # cap: only the first (deterministic order) is proposed, remainder counted
    _, _, capped, capped_proposals = run(cap=1)
    assert len(capped_proposals) == 1 and capped["remainder_over_cap"] == 1
    assert capped_proposals[0]["payload"][dsu.OSM_ELEMENT_KEY] == "node/1"

    # request numbers are deterministic per element+day
    assert dsu.request_no_for("node/1", "2026-12-25") == pharm["request_no"]

    print("test_daily_source_update: OK "
          f"(fetched={report['fetched']} new={report['new_candidates']} "
          f"dup={len(report['possible_duplicates'])} changed={len(report['changed'])} "
          f"missing={len(report['missing_from_extract'])})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
