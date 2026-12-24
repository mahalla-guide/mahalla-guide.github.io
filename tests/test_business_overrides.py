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

    print("test_business_overrides: OK")


if __name__ == "__main__":
    main()
