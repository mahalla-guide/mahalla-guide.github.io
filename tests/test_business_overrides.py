# -*- coding: utf-8 -*-
"""Offline tests for admin business overrides in publish_bridge.

Run: python3 tests/test_business_overrides.py
No network, no secrets, no writes outside a temp SITE_ROOT copy of the
small fixture data the bridge Context needs.
"""
import copy, json, os, shutil, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
os.environ["SITE_ROOT"] = ROOT
import publish_bridge as pb

CTX = pb.Context()
SECTOR = next(iter(CTX.sectors))
VILLAGE = next(iter(CTX.villages))


def rec(bid, name):
    return {"id": bid, "slug": bid, "name_ar": name, "category_slug": SECTOR,
            "subcategory_slug": None, "specialty": None, "description": None,
            "location": {"area_type": "city", "city": "المحلة الكبرى",
                         "village_id": None, "local_unit_id": None,
                         "address_text": "شارع قديم", "coordinates": None},
            "contact": {"phone": "01000000000", "website": None, "facebook": None},
            "working_hours": None, "verification_status": "UNVERIFIED",
            "sources": [{"name": "OpenStreetMap", "url": "https://www.openstreetmap.org/node/1"}],
            "last_reviewed": "2026-12-09"}


def main():
    base = [rec("b00001", "نشاط أول"), rec("b00002", "نشاط ثانٍ"), rec("b00003", "نشاط ثالث")]
    overrides = [
        {"business_id": "b00001", "action": "edit", "updated_at": "2026-12-24T20:00:00Z",
         "fields": {"name_ar": "نشاط أول معدّل",
                    "contact": {"phone": "01111111111"},
                    "location": {"area_type": "village", "village_id": VILLAGE,
                                 "address_text": "عنوان جديد"}}},
        {"business_id": "b00002", "action": "delete", "fields": {}},
        {"business_id": "b00003", "action": "edit",
         "fields": {"name_ar": "x", "evil_field": "y"}},          # rejected: whitelist
        {"business_id": "b99999", "action": "delete", "fields": {}},  # skipped: missing
        {"business_id": "b00003", "action": "edit",
         "fields": {"category_slug": "no-such-sector"}},          # rejected: sector
    ]
    # last duplicate-id override wins in dict order? No: both b00003 rows are
    # processed; the second snapshot would capture the first's result. The
    # DB PK prevents duplicates, so drop the extra fixture row here and
    # test invalid sector separately below.
    overrides = overrides[:4]

    out, applied, state = pb.apply_overrides(copy.deepcopy(base), overrides, CTX,
                                             {"overrides": [], "originals": {}})
    by_id = {r["id"]: r for r in out}
    assert "b00002" not in by_id, "delete must remove the record"
    assert by_id["b00001"]["name_ar"] == "نشاط أول معدّل"
    assert by_id["b00001"]["contact"]["phone"] == "01111111111"
    assert by_id["b00001"]["location"]["village_id"] == VILLAGE
    assert by_id["b00001"]["verification_status"] == "UNVERIFIED", \
        "admin edit must not claim source verification"
    assert any(s.get("name") == "تعديل إداري من لوحة تحكم الدليل"
               for s in by_id["b00001"]["sources"])
    assert by_id["b00003"]["name_ar"] == "نشاط ثالث", "rejected edit leaves record intact"
    statuses = {(a["business_id"], a["status"]) for a in applied}
    assert ("b00001", "applied") in statuses and ("b00002", "applied") in statuses
    assert ("b00003", "rejected") in statuses and ("b99999", "skipped") in statuses

    # Idempotent: same overrides again -> identical output.
    out2, _, state2 = pb.apply_overrides(copy.deepcopy(out), overrides, CTX, state)
    assert out2 == out, "re-applying the same overrides must be a no-op"

    # Restore: removing all overrides brings the originals back exactly.
    out3, applied3, _ = pb.apply_overrides(copy.deepcopy(out), [], CTX, state2)
    assert {r["id"]: r for r in out3} == {r["id"]: r for r in base}, \
        "removing overrides must restore original records"
    assert applied3 == []

    # Invalid sector / village / website are rejected, record untouched.
    for fields in ({"category_slug": "nope"},
                   {"location": {"area_type": "village", "village_id": "v999"}},
                   {"contact": {"website": "javascript:alert(1)"}},
                   {"name_ar": "  "}):
        o, a, _ = pb.apply_overrides(copy.deepcopy(base),
                                     [{"business_id": "b00001", "action": "edit",
                                       "fields": fields}], CTX,
                                     {"overrides": [], "originals": {}})
        assert a[0]["status"] == "rejected", fields
        assert {r["id"]: r for r in o}["b00001"] == base[0]

    # Deactivate: active=false removes like delete, snapshot kept.
    deact = [{"business_id": "b00001", "action": "edit",
              "fields": {"name_ar": "نشاط أول معدّل", "active": False,
                         "contact": {"phone": "01111111111"}}}]
    o, a, st = pb.apply_overrides(copy.deepcopy(base), deact, CTX,
                                  {"overrides": [], "originals": {}})
    assert "b00001" not in {r["id"] for r in o}, "inactive must leave public records"
    assert a[0]["status"] == "applied" and a[0]["active"] is False
    assert st["originals"]["b00001"] == base[0], "snapshot must keep the original"
    # Idempotent while inactive.
    o2, _, st2 = pb.apply_overrides(copy.deepcopy(o), deact, CTX, st)
    assert o2 == o
    # Edit while inactive: fields change, still inactive.
    deact_edit = [{"business_id": "b00001", "action": "edit",
                   "fields": {"name_ar": "اسم أثناء الإيقاف", "active": False}}]
    o3, a3, st3 = pb.apply_overrides(copy.deepcopy(o2), deact_edit, CTX, st2)
    assert "b00001" not in {r["id"] for r in o3} and a3[0]["active"] is False
    assert a3[0]["name_ar"] == "اسم أثناء الإيقاف"
    # Reactivate: active=true brings it back with the edited fields.
    react = [{"business_id": "b00001", "action": "edit",
              "fields": {"name_ar": "اسم أثناء الإيقاف", "active": True}}]
    o4, a4, st4 = pb.apply_overrides(copy.deepcopy(o3), react, CTX, st3)
    back = {r["id"]: r for r in o4}["b00001"]
    assert back["name_ar"] == "اسم أثناء الإيقاف" and a4[0]["active"] is True
    # Restore-original after deactivation returns the exact original.
    o5, _, _ = pb.apply_overrides(copy.deepcopy(o3), [], CTX, st3)
    assert {r["id"]: r for r in o5} == {r["id"]: r for r in base}
    # Non-boolean active is rejected, record untouched.
    o6, a6, _ = pb.apply_overrides(copy.deepcopy(base),
        [{"business_id": "b00001", "action": "edit", "fields": {"active": "no"}}],
        CTX, {"overrides": [], "originals": {}})
    assert a6[0]["status"] == "rejected"
    assert {r["id"]: r for r in o6}["b00001"] == base[0]

    # Regression (2027-01-02): admin hide sends full location incl.
    # coordinates/google_maps_url; it must not reject active=false.
    hide = [{"business_id": "b00001", "action": "edit",
             "fields": {"active": False, "name_ar": "Error",
                        "location": {"area_type": "city", "village_id": None,
                                     "address_text": None,
                                     "coordinates": {"lat": 30.95, "lon": 31.15},
                                     "google_maps_url": None}}}]
    o7, a7, _ = pb.apply_overrides(copy.deepcopy(base), hide, CTX,
                                   {"overrides": [], "originals": {}})
    assert a7[0]["status"] == "applied" and a7[0]["active"] is False, a7
    assert "b00001" not in {r["id"] for r in o7}

    print("test_business_overrides: OK")


if __name__ == "__main__":
    main()
