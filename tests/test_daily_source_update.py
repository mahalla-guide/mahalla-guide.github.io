# -*- coding: utf-8 -*-
"""Offline tests for scripts/daily_source_update.py (no network, no secrets).

Run: python3 tests/test_daily_source_update.py
Covers: new POI proposal payload, already-in-directory, already-proposed,
name duplicate, unmapped/unnamed skipped, out-of-scope, changed record
(report only), missing-from-extract (report only), the per-run cap, and
the anti-duplication conditions: duplicate name vs an existing request,
duplicate phone (format-insensitive), nearby+similar-name, in-run
duplicates, unique-violation handling, and the two distinct Barakat
mosques (105 m apart, same kind) NOT blocking each other.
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

    anti_duplication()
    unique_violation()
    overpass_fallback()
    print("test_daily_source_update: OK "
          f"(fetched={report['fetched']} new={report['new_candidates']} "
          f"dup={len(report['possible_duplicates'])} changed={len(report['changed'])} "
          f"missing={len(report['missing_from_extract'])})")
    return 0


def anti_duplication():
    # --- duplicate by name vs an existing request (any status/source) ---
    pois, _ = dsu.parse_overpass({"elements": [
        el("node", 10, 30.9700, 31.1650, name="ورشة الحاج محمود", amenity="cafe"),
        # duplicate by phone vs directory, different writing of the number
        el("node", 11, 30.9750, 31.1700, name="صيدلية الشفاء", amenity="pharmacy",
           phone="+20 100 123 4567"),
        # duplicate by phone vs an existing request
        el("node", 12, 30.9760, 31.1710, name="مطعم جديد", amenity="restaurant",
           phone="0020 111 222 3333"),
        # nearby (about 60 m) + similar name vs a directory record
        el("node", 13, 30.9705, 31.1655, name="صيدلية النور الجديدة", amenity="pharmacy"),
        # in-run duplicate: same activity as node/14 under another element
        el("node", 14, 30.9800, 31.1800, name="كافيه الياسمين", amenity="cafe"),
        el("node", 15, 30.9802, 31.1802, name="كافيه الياسمين", amenity="cafe"),
        # the two Barakat mosques: 105 m apart, same kind, distinct names.
        # Real coordinates from the 2026-12-24 dry-run; both must propose.
        el("node", 11962805678, 31.181059, 31.1743179,
           name="المسجد الكبير بعزبة بركات", amenity="place_of_worship"),
        el("node", 11962830672, 31.1816863, 31.1734858,
           name="مسجد عزبة محمد بركات", amenity="place_of_worship"),
    ]})
    anchors = ANCHORS + [("أبو النجاة", 31.1800, 31.1750, "village", "v051")]
    records = [
        {"id": "b02000", "name_ar": "صيدليه الشفاء الاصليه",
         "contact": {"phone": "01001234567"}},
        {"id": "b02001", "name_ar": "صيدلية النور", "subcategory_slug": "pharmacies",
         "contact": {"phone": None},
         "location": {"coordinates": {"lat": 30.9700, "lon": 31.1650}}},
    ]
    requests = [
        {"request_no": "MG-20261201-AAAAA", "business_name": "ورشة الحاج محمود",
         "status": "جديد", "source": "web", "payload": {"اسم النشاط": "ورشة الحاج محمود"}},
        {"request_no": "MG-20261201-BBBBB", "business_name": "مطعم قديم",
         "status": "قيد المراجعة", "source": "web",
         "payload": {"اسم النشاط": "مطعم قديم", "رقم هاتف النشاط": "01112223333"}},
    ]
    report, proposals = dsu.classify(pois, records, [], requests,
                                     anchors, 20, "2026-12-25", SUB_NAMES)
    reasons = {d["element"]: d["reason"] for d in report["duplicates"]}
    assert reasons == {"node/10": "duplicate_name",
                       "node/11": "duplicate_phone",
                       "node/12": "duplicate_phone",
                       "node/13": "duplicate_nearby",
                       "node/15": "duplicate_name"}, reasons
    proposed = {p["payload"][dsu.OSM_ELEMENT_KEY] for p in proposals}
    assert proposed == {"node/14", "node/11962805678", "node/11962830672"}, proposed
    # coordinates ride along in the payload for later dedupe/approval checks
    mosque = [p for p in proposals
              if p["payload"][dsu.OSM_ELEMENT_KEY] == "node/11962805678"][0]
    assert mosque["payload"][dsu.COORDS_KEY] == "31.1810590,31.1743179"
    # name similarity tuning: Barakat pair not similar, variants are
    assert not dsu.similar_name("المسجد الكبير بعزبة بركات", "مسجد عزبة محمد بركات")
    assert dsu.similar_name("صيدلية النور الجديدة", "صيدلية النور")
    assert dsu.phone_key("+20 100 123 4567") == dsu.phone_key("01001234567")
    print("anti-duplication: OK (name/phone/nearby/in-run blocked; "
          "Barakat mosques both proposed)")


def unique_violation():
    import urllib.error
    calls = []

    def fake_request(method, path, body=None):
        calls.append(body["request_no"])
        if body["request_no"].endswith("DUP"):
            raise urllib.error.HTTPError(path, 409, "Conflict", {}, None)
        return 201, None

    original = dsu.supabase_request
    dsu.supabase_request = fake_request
    try:
        rows = [{"request_no": "MG-20261225-OK111", "payload": {}},
                {"request_no": "MG-20261225-DUP", "payload": {dsu.OSM_ELEMENT_KEY: "node/1"}}]
        inserted, errors, skipped = dsu.insert_proposals(rows)
    finally:
        dsu.supabase_request = original
    assert inserted == ["MG-20261225-OK111"], inserted
    assert errors == [], errors
    assert skipped == [{"request_no": "MG-20261225-DUP", "element": "node/1",
                        "reason": "already_proposed"}], skipped
    print("unique-violation handling: OK (409 treated as already proposed)")



def overpass_fallback():
    """A dead first Overpass mirror must not lose the day (2026-12-29):
    fetch falls through to the next endpoint; all-dead raises."""
    import io, json, urllib.error, urllib.request

    class Resp:
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def read(self): return json.dumps({"elements": []}).encode()

    calls = []
    def flaky(req, timeout=None):
        calls.append(req.full_url)
        if "dead" in req.full_url:
            raise urllib.error.HTTPError(req.full_url, 504, "Gateway Timeout", {}, None)
        return Resp()

    original = urllib.request.urlopen
    urllib.request.urlopen = flaky
    try:
        out = dsu.fetch_overpass((30.9, 31.1, 31.0, 31.2),
                                 urls=("https://dead.example/api", "https://ok.example/api"),
                                 sleep=lambda _: None)
        assert out == {"elements": []}, out
        assert calls.count("https://dead.example/api") == 2, calls
        try:
            dsu.fetch_overpass((30.9, 31.1, 31.0, 31.2),
                               urls=("https://dead.example/api",),
                               sleep=lambda _: None)
            raise AssertionError("all-dead endpoints must raise")
        except RuntimeError as ex:
            assert "dead.example" in str(ex) and "504" in str(ex), ex
    finally:
        urllib.request.urlopen = original
    print("overpass fallback: OK (dead mirror retried, next mirror used, all-dead raises)")

if __name__ == "__main__":
    sys.exit(main())
