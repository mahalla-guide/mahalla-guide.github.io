# -*- coding: utf-8 -*-
"""City district wins over nearest village (Yusuf, 2027-01-02)."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import publish_bridge as pb

def rec(village, district, street):
    return {"id": "b00001", "location": {
        "area_type": "village" if village else "city", "village_id": village,
        "hamlet_id": None, "district_id": district, "local_unit_id": "u010",
        "street": street, "address_text": None, "neighborhood": None}}

# village + district, address قسم 2 -> city n002 (address beats source n001)
r = [rec("v048", "n001", "شارع سعد محمد سعد، المحلة الكبرى (قسم 2)")]
assert pb.normalize_city_district(r) == 1
assert r[0]["location"]["area_type"] == "city"
assert r[0]["location"]["village_id"] is None
assert r[0]["location"]["local_unit_id"] is None
assert r[0]["location"]["district_id"] == "n002"

# no قسم in address -> source district kept
r = [rec("v063", "n002", "شارع مصطفى كامل")]
assert pb.normalize_city_district(r) == 1
assert r[0]["location"]["district_id"] == "n002"

# قسم اول in words -> n001
r = [rec("v056", "n002", "المحجوب خلف قسم اول")]
pb.normalize_city_district(r)
assert r[0]["location"]["district_id"] == "n001"

# pure village (no district) untouched; pure city untouched
r = [rec("v048", None, "بطينة"), rec(None, "n001", "قسم 2")]
assert pb.normalize_city_district(r) == 0
assert r[0]["location"]["village_id"] == "v048"
assert r[1]["location"]["district_id"] == "n001"

print("ok")
