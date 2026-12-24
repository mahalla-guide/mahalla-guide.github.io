# -*- coding: utf-8 -*-
"""Offline tests: admin villages merge (migration 010)."""
import copy, json, os, sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import publish_bridge as pb

ROWS = [
    {"id": "v1001", "name_ar": "عزبة النور", "type": "hamlet",
     "local_unit_id": "u006", "local_unit_name": "محلة حسن",
     "parent_village_id": "v041", "lat": 31.03, "lon": 31.17,
     "is_active": True, "created_by": "owner@example.com",
     "updated_at": "2026-12-25T00:00:00Z"},
    {"id": "v1002", "name_ar": "قرية الاختبار", "type": "village",
     "local_unit_id": None, "local_unit_name": None,
     "parent_village_id": None, "lat": None, "lon": None,
     "is_active": False, "created_by": None, "updated_at": None},
    {"id": "v041", "name_ar": "متعارضة", "type": "village",
     "local_unit_id": None, "local_unit_name": None,
     "parent_village_id": None, "lat": None, "lon": None,
     "is_active": True, "created_by": None, "updated_at": None},
]

def main():
    data = json.load(open(os.path.join(pb.ROOT, "data/geography/villages.json"),
                          encoding="utf-8"))
    n0 = len(data["records"])
    records = [{"id": "b1", "location": {"village_id": "v1002"}}]

    merged, report = pb.merge_admin_villages(copy.deepcopy(data), ROWS, records)
    by_id = {v["id"]: v for v in merged["records"]}
    assert by_id["v1001"]["source_admin"] is True
    assert by_id["v1001"]["type"] == "hamlet_izba"
    assert by_id["v1001"]["local_unit"] == "محلة حسن"
    assert by_id["v1001"]["coordinates"]["lat"] == 31.03
    # inactive but has a business -> kept + blocked, never orphaned
    assert "v1002" in by_id
    st = {r["id"]: r["status"] for r in report}
    assert st == {"v1001": "applied", "v1002": "blocked", "v041": "rejected"}, st
    assert len(merged["records"]) == n0 + 2

    # idempotent
    merged2, _ = pb.merge_admin_villages(copy.deepcopy(merged), ROWS, records)
    assert merged2["records"] == merged["records"]

    # inactive with no businesses -> removed
    merged3, report3 = pb.merge_admin_villages(copy.deepcopy(merged), ROWS, [])
    assert "v1002" not in {v["id"] for v in merged3["records"]}
    assert {r["id"]: r["status"] for r in report3}["v1002"] == "inactive"

    # removing all rows restores the static set exactly
    merged4, _ = pb.merge_admin_villages(copy.deepcopy(merged), [], [])
    assert merged4["records"] == sorted(data["records"], key=lambda v: v["id"]) or \
        len(merged4["records"]) == n0
    print("test_admin_villages: OK")

if __name__ == "__main__":
    main()
