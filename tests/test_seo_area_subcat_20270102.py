import importlib.util, os
spec = importlib.util.spec_from_file_location(
    "pb", os.path.join(os.path.dirname(__file__), "..", "scripts", "publish_bridge.py"))
pb = importlib.util.module_from_spec(spec); spec.loader.exec_module(pb)

# explicit قسم in address derives district for a city record
r = [{"location": {"area_type": "city", "village_id": None, "district_id": None,
                   "address_text": "شارع البحر، المحلة الكبرى قسم 2"}}]
assert pb.normalize_city_district(r) == 1 and r[0]["location"]["district_id"] == "n002"
r = [{"location": {"area_type": "city", "village_id": None, "district_id": None,
                   "address_text": "شكري القوتلي، المحلة الكبرى قسم 1"}}]
assert pb.normalize_city_district(r) == 1 and r[0]["location"]["district_id"] == "n001"
# conflicting signals hold
r = [{"location": {"area_type": "city", "village_id": None, "district_id": None,
                   "address_text": "المحلة الكبرى (قسم 2)، قسم أول المحلة الكبرى"}}]
assert pb.normalize_city_district(r) == 0 and r[0]["location"]["district_id"] is None
# no signal: untouched; village record untouched
r = [{"location": {"area_type": "city", "village_id": None, "district_id": None,
                   "address_text": "شارع البحر"}},
     {"location": {"area_type": "village", "village_id": "v001", "district_id": None,
                   "address_text": "قسم 2"}}]
assert pb.normalize_city_district(r) == 0

class Ctx:  # minimal stand-in for publish_bridge.Context
    sub_names = {"restaurants": "المطاعم", "fast-food": "الوجبات السريعة"}
    sub_sector = {"restaurants": "food-restaurants", "fast-food": "food-restaurants"}
recs = [{"category_slug": "food-restaurants", "subcategory_slug": None, "specialty": "المطاعم"},
        {"category_slug": "food-restaurants", "subcategory_slug": None, "specialty": "مطعم وجبات سريعة"},
        {"category_slug": "trade-shopping", "subcategory_slug": None, "specialty": "المطاعم"},
        {"category_slug": "food-restaurants", "subcategory_slug": "cafes", "specialty": "المطاعم"}]
assert pb.derive_subcategories(recs, Ctx()) == 2
assert recs[0]["subcategory_slug"] == "restaurants"
assert recs[1]["subcategory_slug"] == "fast-food"
assert recs[2]["subcategory_slug"] is None and recs[3]["subcategory_slug"] == "cafes"
print("ok")
