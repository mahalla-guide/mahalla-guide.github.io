# -*- coding: utf-8 -*-
"""Build business records from declared open sources (OSM Geofabrik extract 2026-12-09).
Only records with a declared source; area assignment by distance is flagged as automatic.
Writes data/businesses/records.json. No invented data: missing fields stay null/absent."""
import json, os, math, unicodedata as uc

ROOT = os.environ.get("SITE_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TODAY = "2026-12-09"
EXTRACT_NOTE = "Geofabrik Egypt extract 2026-12-09 (ODbL), via OSM"

def norm(s):
    s = uc.normalize("NFKD", s or "")
    s = "".join(c for c in s if not uc.combining(c))
    for a, b in [("أ","ا"),("إ","ا"),("آ","ا"),("ى","ي"),("ة","ه")]:
        s = s.replace(a, b)
    return s.replace(" ", "")

KIND_MAP = {  # osm kind -> (sector_slug, subcategory_slug or None)
 "amenity=pharmacy": ("health-medical", "pharmacies"),
 "amenity=restaurant": ("food-restaurants", "restaurants"),
 "amenity=fast_food": ("food-restaurants", "fast-food"),
 "amenity=cafe": ("food-restaurants", "cafes"),
 "amenity=place_of_worship": ("public-services", "worship"),
 "amenity=fuel": ("automotive-transport", None),
 "amenity=hospital": ("health-medical", "hospitals"),
 "amenity=clinic": ("health-medical", "clinics"),
 "amenity=school": ("education", None),
 "amenity=bank": ("financial-services", "banks"),
 "amenity=community_centre": ("public-services", "community-centers"),
 "amenity=grave_yard": ("public-services", None),
 "amenity=cinema": ("events-entertainment", "entertainment-venues"),
 "amenity=casino": ("events-entertainment", None),
 "shop=supermarket": ("trade-shopping", "supermarket"),
 "shop=clothes": ("trade-shopping", "clothing"),
 "shop=bakery": ("food-restaurants", "bakeries"),
 "shop=confectionery": ("food-restaurants", "desserts"),
 "shop=houseware": ("trade-shopping", "home-supplies"),
 "shop=electronics": ("trade-shopping", "electronics"),
 "shop=department_store": ("trade-shopping", None),
 "shop=wine": ("trade-shopping", None),
 "shop=jewelry": ("trade-shopping", "gold-jewelry"),
 "office=telecommunication": ("professional-services", None),
 "office=company": ("professional-services", None),
 "office=government": ("public-services", "government-offices"),
 "leisure=fitness_centre": ("events-entertainment", "clubs"),
 "leisure=sports_centre": ("events-entertainment", "clubs"),
 "tourism=hostel": ("events-entertainment", None),
 "tourism=guest_house": ("events-entertainment", None),
 "tourism=artwork": ("events-entertainment", None),
}

pois = json.load(open(os.path.join(ROOT,"data/businesses/osm-extract-nodes-2026-12-09.json"),encoding="utf-8")) + \
       json.load(open(os.path.join(ROOT,"data/businesses/osm-extract-ways-2026-12-09.json"),encoding="utf-8"))
villages = json.load(open(os.path.join(ROOT,"data/geography/villages.json"),encoding="utf-8"))["records"]
units = json.load(open(os.path.join(ROOT,"data/geography/local-units.json"),encoding="utf-8"))["records"]
VBYNAME = {norm(v["name_ar"]): v for v in villages}

anchors = [(v["name_ar"], v["coordinates"]["lat"], v["coordinates"]["lon"], "village", v["id"]) for v in villages if v.get("coordinates")]
anchors += [("مدينة المحلة الكبرى", 30.9685, 31.1636, "city", None)]

def hav(a,b,c,d):
    R=6371.0; p1,p2=math.radians(a),math.radians(c)
    dp=math.radians(c-a); dl=math.radians(d-b)
    x=math.sin(dp/2)**2+math.cos(p1)*math.cos(p2)*math.sin(dl/2)**2
    return 2*R*math.asin(math.sqrt(x))

records, dropped = [], []
seen = set()
for p in pois:
    key = (norm(p["name"]), p["kind"], round(p["lat"],3), round(p["lon"],3))
    if key in seen: continue
    seen.add(key)
    best = min(anchors, key=lambda a: hav(p["lat"],p["lon"],a[1],a[2]))
    dist = hav(p["lat"],p["lon"],best[1],best[2])
    if dist > 6.0:
        dropped.append((p["name"], p["kind"], round(dist,1), best[0])); continue
    sector, sub = KIND_MAP.get(p["kind"], (None, None))
    if not sector:
        dropped.append((p["name"], p["kind"], "unmapped", "")); continue
    auto_note = f"إسناد المنطقة تلقائي بأقرب نقطة موسومة ({best[0]}، {dist:.1f} كم) — يحتاج تأكيداً"
    loc = {"area_type": "city", "city": "المحلة الكبرى",
           "village_id": None, "hamlet_id": None, "district_id": None, "local_unit_id": None,
           "neighborhood": None, "street": None, "address_text": None,
           "coordinates": {"lat": p["lat"], "lon": p["lon"], "source": "OpenStreetMap (" + p["osm"] + ")", "precision": "دقيقة على مستوى المبنى/النقطة في OSM"},
           "google_maps_url": None}
    if best[3] == "village":
        loc["area_type"] = "village"; loc["village_id"] = best[4]
    bid = f"b{len(records)+1:05d}"
    records.append({
        "id": bid, "slug": bid,
        "name_ar": p["name_ar"] or p["name"], "name_en": p.get("name_en"), "name_popular": None,
        "logo": None, "photo": None, "description": None,
        "category_slug": sector, "subcategory_slug": sub, "specialty": None,
        "location": loc,
        "contact": {"phone": p.get("phone"), "whatsapp": None, "website": None, "facebook": None},
        "working_hours": None, "services": [],
        "verification_status": "UNVERIFIED",
        "sources": [{"type": "open_data", "title": "OpenStreetMap", "url": f"https://www.openstreetmap.org/{p['osm']}", "extract": EXTRACT_NOTE, "checked_at": TODAY}],
        "data_extracted_at": TODAY, "last_reviewed": TODAY,
        "osm_element": p["osm"], "osm_kind": p["kind"],
        "area_assignment": {"method": "nearest_anchor_by_distance", "anchor": best[0], "distance_km": round(dist,2), "note": auto_note},
    })

out = {"metadata": {"generated": TODAY, "count": len(records),
        "policy": "كل سجل من مصدر معلن؛ الإسناد الجغرافي بالمسافة موسوم كتلقائي ويحتاج تأكيداً؛ لا بيانات مختلقة",
        "dropped_out_of_scope": dropped},
       "records": records}
json.dump(out, open(os.path.join(ROOT,"data/businesses/records.json"),"w",encoding="utf-8"), ensure_ascii=False, indent=2)
print("records:", len(records), "dropped:", len(dropped))
import collections
print(collections.Counter(r["category_slug"] for r in records).most_common())
print("phones:", sum(1 for r in records if r["contact"]["phone"]))
