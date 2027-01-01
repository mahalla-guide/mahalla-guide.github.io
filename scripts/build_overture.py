# -*- coding: utf-8 -*-
"""Merge Overture Maps places (CDLA-Permissive) into business records.
Scope: locality in Mahalla set, or within 6km of a known anchor. Dedupe vs existing OSM records
(norm-name + <150m). Double-sourced records become PUBLISHED; single-source stay UNVERIFIED."""
import json, os, math, unicodedata as uc, collections

ROOT = os.environ.get("SITE_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TODAY = "2026-12-09"

def norm(s):
    s = uc.normalize("NFKD", s or "")
    s = "".join(c for c in s if not uc.combining(c))
    for a, b in [("أ","ا"),("إ","ا"),("آ","ا"),("ى","ي"),("ة","ه")]:
        s = s.replace(a, b)
    return s.replace(" ", "")

MAHALLA_LOCALITIES = {"المحلة الكبرى قسم 1", "المحلة الكبرى قسم 2", "مركز المحلة الكبرى",
                      "el-mahalla el-kubra", "el mahalla el kobra", "المحلة الكبرى"}
GENERIC = {"الغربية", None, "", "egypt", "مصر"}

OMAP = {
 "fashion_and_apparel_store": ("trade-shopping", "clothing"),
 "restaurant": ("food-restaurants", "restaurants"),
 "casual_eatery": ("food-restaurants", "restaurants"),
 "fast_food_restaurant": ("food-restaurants", "fast-food"),
 "cafe": ("food-restaurants", "cafes"),
 "coffee_shop": ("food-restaurants", "cafes"),
 "hardware_home_and_garden_store": ("trade-shopping", "home-supplies"),
 "shopping": ("trade-shopping", None),
 "shopping_mall": ("trade-shopping", None),
 "specialty_store": ("trade-shopping", None),
 "food_and_beverage_store": ("trade-shopping", "grocery"),
 "electronics_store": ("trade-shopping", "electronics"),
 "personal_care_and_beauty_store": ("trade-shopping", None),
 "flowers_and_gifts_store": ("trade-shopping", None),
 "books_music_and_video_store": ("trade-shopping", None),
 "arts_crafts_and_hobby_store": ("trade-shopping", None),
 "vehicle_parts_store": ("automotive-transport", "spare-parts"),
 "dental_clinic": ("health-medical", "dental"),
 "hospital": ("health-medical", "hospitals"),
 "pharmacy_and_drug_store": ("health-medical", "pharmacies"),
 "diagnostics_imaging_or_lab_service": ("health-medical", "labs"),
 "health_care": ("health-medical", "clinics"),
 "specialized_health_care": ("health-medical", "clinics"),
 "physical_medicine_and_rehabilitation": ("health-medical", "physical-therapy"),
 "surgery": ("health-medical", "clinics"),
 "reproductive_perinatal_and_womens_care": ("health-medical", "clinics"),
 "professional_service": ("professional-services", None),
 "corporate_or_business_office": ("professional-services", None),
 "b2b_service": ("professional-services", None),
 "technical_service": ("professional-services", "it-services"),
 "printing_service": ("professional-services", "printing"),
 "design_service": ("professional-services", None),
 "media_service": ("professional-services", None),
 "attorney_or_law_firm": ("professional-services", "lawyers"),
 "real_estate_service": ("professional-services", None),
 "travel_service": ("professional-services", None),
 "muslim_place_of_worship": ("public-services", "worship"),
 "christian_place_of_worship": ("public-services", "worship"),
 "government_office": ("public-services", "government-offices"),
 "social_or_community_service": ("public-services", "ngos"),
 "library": ("education", "libraries"),
 "place_of_learning": ("education", None),
 "education": ("education", None),
 "elementary_school": ("education", "public-schools"),
 "preschool": ("education", "nurseries"),
 "college_university": ("education", "institutes"),
 "gym": ("events-entertainment", "clubs"),
 "wellness_service": ("events-entertainment", None),
 "event_or_party_service": ("events-entertainment", "event-planning"),
 "event_venue": ("events-entertainment", "wedding-halls"),
 "lodging": ("events-entertainment", "rest-houses"),
 "automotive_service": ("maintenance-crafts", "car-repair"),
 "auto_dealer": ("automotive-transport", "car-dealers"),
 "home_service": ("maintenance-crafts", None),
 "building_or_construction_service": ("maintenance-crafts", "contracting"),
 "personal_or_beauty_service": ("maintenance-crafts", None),
}

data = json.load(open("/tmp/overture-mahalla.geojson", encoding="utf-8"))["features"]
recs_path = os.path.join(ROOT, "data/businesses/records.json")
out = json.load(open(recs_path, encoding="utf-8"))
records = out["records"]

villages = json.load(open(os.path.join(ROOT,"data/geography/villages.json"),encoding="utf-8"))["records"]
anchors = [(v["name_ar"], v["coordinates"]["lat"], v["coordinates"]["lon"], "village", v["id"]) for v in villages if v.get("coordinates")]
anchors.append(("مدينة المحلة الكبرى", 30.9685, 31.1636, "city", None))

def hav(a,b,c,d):
    R=6371.0; p1,p2=math.radians(a),math.radians(c)
    dp=math.radians(c-a); dl=math.radians(d-b)
    x=math.sin(dp/2)**2+math.cos(p1)*math.cos(p2)*math.sin(dl/2)**2
    return 2*R*math.asin(math.sqrt(x))

kept_raw, dropped = [], collections.Counter()
for x in data:
    p = x["properties"]
    lon, lat = x["geometry"]["coordinates"][:2]
    addr = (p.get("addresses") or [{}])[0]
    locality = (addr.get("locality") or "").strip() or None
    loc_l = locality.lower() if locality else None
    best = min(anchors, key=lambda a: hav(lat, lon, a[1], a[2]))
    dist = hav(lat, lon, best[1], best[2])
    if loc_l in MAHALLA_LOCALITIES:
        if dist > 12: dropped["locality_but_far"] += 1; continue
    elif loc_l in GENERIC or locality is None:
        if dist > 6: dropped["far"] += 1; continue
    else:
        dropped["other_markaz"] += 1; continue
    name = (p.get("names") or {}).get("primary")
    if not name: dropped["unnamed"] += 1; continue
    cat = p.get("basic_category") or (p.get("categories") or {}).get("primary")
    if cat not in OMAP: dropped["unmapped_cat"] += 1; continue
    kept_raw.append((x, name, cat, locality, best, dist))

print("kept:", len(kept_raw), "dropped:", dict(dropped))

# dedupe vs existing + within overture itself
def close(a_lat, a_lon, b_lat, b_lon): return hav(a_lat, a_lon, b_lat, b_lon) < 0.15
existing = [(norm(r["name_ar"]), r["location"]["coordinates"]["lat"], r["location"]["coordinates"]["lon"], r) for r in records]
added = merged = 0
for x, name, cat, locality, best, dist in kept_raw:
    p = x["properties"]
    lon, lat = x["geometry"]["coordinates"][:2]
    n = norm(name)
    src_url = None
    for s in p.get("sources", []):
        if s.get("record_id"):
            src_url = f"https://www.facebook.com/{s['record_id']}" if s.get("dataset") == "meta" else None
            break
    overture_src = {"type": "open_data", "title": "Overture Maps (مصدرها الأساسي Meta)",
                    "url": "https://overturemaps.org/", "record_id": x.get("id"),
                    "extract": "Overture Places release 2026-11 (CDLA-Permissive-2.0)", "checked_at": TODAY}
    dup = next((r for en, elat, elon, r in existing if en == n and close(lat, lon, elat, elon)), None)
    if dup:
        if not any(s.get("title", "").startswith("Overture") for s in dup["sources"]):
            dup["sources"].append(overture_src)
            dup["verification_status"] = "PUBLISHED"
            if not dup["contact"]["phone"] and (p.get("phones") or [None])[0]:
                dup["contact"]["phone"] = p["phones"][0]
            merged += 1
        continue
    sector, sub = OMAP[cat]
    bid = f"b{len(records)+1:05d}"
    phones = p.get("phones") or []
    websites = p.get("websites") or []
    socials = p.get("socials") or []
    loc = {"area_type": "city", "city": "المحلة الكبرى",
           "village_id": None, "hamlet_id": None,
           "district_id": ("n001" if locality == "المحلة الكبرى قسم 1" else "n002" if locality == "المحلة الكبرى قسم 2" else None),
           "local_unit_id": None, "neighborhood": None, "street": (p.get("addresses") or [{}])[0].get("freeform"),
           "address_text": None,
           "coordinates": {"lat": round(lat,6), "lon": round(lon,6), "source": "Overture Maps", "precision": "نقطة POI من Overture"},
           "google_maps_url": None}
    if best[3] == "village" and dist <= 2.5 and not loc["district_id"]:
        loc["area_type"] = "village"; loc["village_id"] = best[4]
    r = {"id": bid, "slug": bid, "name_ar": name, "name_en": None, "name_popular": None,
         "logo": None, "photo": None, "description": None,
         "category_slug": sector, "subcategory_slug": sub, "specialty": None,
         "location": loc,
         "contact": {"phone": phones[0] if phones else None, "whatsapp": None,
                     "website": websites[0] if websites else None,
                     "facebook": socials[0] if socials else None},
         "working_hours": None, "services": [],
         "verification_status": "UNVERIFIED",
         "sources": [overture_src],
         "data_extracted_at": TODAY, "last_reviewed": TODAY,
         "osm_element": None, "osm_kind": None, "overture_id": x.get("id"),
         "area_assignment": {"method": "source_locality" if loc["district_id"] else "nearest_anchor_by_distance",
                             "anchor": locality or best[0], "distance_km": round(dist,2),
                             "note": "الإسناد من حقل المنطقة في المصدر" if loc["district_id"] else f"إسناد تلقائي بأقرب نقطة موسومة ({best[0]}، {dist:.1f} كم) — يحتاج تأكيداً"}}
    records.append(r)
    existing.append((n, round(lat,6), round(lon,6), r))
    added += 1

out["metadata"]["count"] = len(records)
out["metadata"]["overture_merge"] = {"date": TODAY, "added": added, "merged_with_osm": merged, "dropped": dict(dropped)}
json.dump(out, open(recs_path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print(f"added {added} overture records, merged {merged} with OSM, total {len(records)}")
