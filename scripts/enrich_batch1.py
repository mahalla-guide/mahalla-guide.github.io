# -*- coding: utf-8 -*-
"""Batch 1: verification-level fields on all records, Factories sector (relabel by NAME, unverified),
OSM Overpass additions, source registry, import log, duplicate REVIEW list (no merging)."""
import json, os, re, math, collections, unicodedata as uc
ROOT = os.environ.get("SITE_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TODAY = "2026-12-10"
P = lambda *a: os.path.join(ROOT, *a)
db = json.load(open(P("data/businesses/records.json"), encoding="utf-8")); R = db["records"]
cats = json.load(open(P("data/categories/categories.json"), encoding="utf-8"))

# 1) Factories sector (only created when it has records)
FACT = {"slug": "industry-factories", "name_ar": "مصانع المحلة الكبرى", "name_en": "Factories", "subcategories": [
 {"slug": "textile-spinning-weaving", "name_ar": "الغزل والنسيج والمنسوجات"},
 {"slug": "garments", "name_ar": "الملابس الجاهزة"},
 {"slug": "home-furnishings", "name_ar": "المفروشات والوبريات"},
 {"slug": "dyeing-printing-finishing", "name_ar": "الصباغة والطباعة والتجهيز"},
 {"slug": "plastics-packaging", "name_ar": "البلاستيك والتعبئة"},
 {"slug": "food-manufacturing", "name_ar": "التصنيع الغذائي"},
 {"slug": "metal-machinery", "name_ar": "المعادن والماكينات"},
 {"slug": "wood-furniture", "name_ar": "الأخشاب والأثاث"},
 {"slug": "other-manufacturing", "name_ar": "تصنيع آخر (النشاط غير محدد)"}]}
if not any(c["slug"] == FACT["slug"] for c in cats["records"]):
    FACT["id"] = "cat13"; FACT["sort_order"] = 13; cats["records"].append(FACT)
    cats["metadata"]["record_count"] = len(cats["records"])

INCLUDE = re.compile(r"مصنع|مصانع|factory|لصناعة|لصناعات|للصناعات|الصناعات النسيجيه|صناعات|غزل ونسيج|textile|منسوجات|للوبريات|للتصنيع|للتصنيع", re.I)
EXCLUDE_IDS = {"b00009","b00080","b00012","b00018","b00082","b00173","b00194","b00290","b00291","b00342","b00879","b01265","b01399","b01495","b01518","b01712","b02024","b02101","b02274","b02418","b02529","b02599","b01099"}
# excluded because: club/cinema/co-op shop/food shop/institute/academy/fabric importer-seller/print shop/ad/beauty/service. kept in original sector.
def sub(n):
    t = n.lower()
    if re.search(r"ملابس|عباي|يونيفورم|hijab|scarf|ترنج|sport|جاكيت|بيجامه", t): return "garments"
    if re.search(r"مفروشات|وبريات|بطاطين|لحاف|مراتب", t): return "home-furnishings"
    if re.search(r"غزل|نسيج|منسوج|textile|قماش|بيليسيه", t): return "textile-spinning-weaving"
    if re.search(r"اثاث|أثاث|خشب|furniture", t): return "wood-furniture"
    if re.search(r"بلاستيك|تعبئ|كرتون", t): return "plastics-packaging"
    return "other-manufacturing"
moved = []
for r in R:
    if r["category_slug"] == "industry-factories": continue
    nm = (r["name_ar"] or "") + " " + (r["name_en"] or "")
    if r["id"] in EXCLUDE_IDS or not INCLUDE.search(nm): continue
    if r["id"] == "b02402": pass  # شركه غزل ونسيج المحله: handled below (included)
    r["previous_category_slug"] = r["category_slug"]; r["previous_subcategory_slug"] = r.get("subcategory_slug")
    r["category_slug"] = "industry-factories"; r["subcategory_slug"] = sub(nm)
    r["classification_basis"] = "name"
    moved.append(r["id"])

# 2) OSM Overpass additions (in-scope only, checked by distance to anchors)
ov = {f"{e['type']}/{e['id']}": e for e in json.load(open(P("data/businesses/osm-overpass-2026-12-10.json")))["elements"]}
have_osm = {r.get("osm_element") for r in R}
nxt = max(int(r["id"][1:]) for r in R) + 1
added = []
e = ov.get("node/10171544311")
if e and "node/10171544311" not in have_osm:
    t = e["tags"]
    R.append({"id": f"b{nxt:05d}", "slug": f"b{nxt:05d}", "name_ar": t["name"], "name_en": None, "name_popular": None, "logo": None, "photo": None,
      "description": None, "category_slug": "industry-factories", "subcategory_slug": "home-furnishings", "specialty": None,
      "location": {"area_type": "village", "city": "المحلة الكبرى", "village_id": "v038", "hamlet_id": None, "district_id": None, "local_unit_id": None, "neighborhood": None, "street": None, "address_text": None,
        "coordinates": {"lat": e["lat"], "lon": e["lon"], "source": "OpenStreetMap (node/10171544311)", "precision": "نقطة في OSM"}, "google_maps_url": None},
      "contact": {"phone": None, "whatsapp": None, "website": None, "facebook": None}, "working_hours": None, "services": [],
      "verification_status": "UNVERIFIED",
      "sources": [{"type": "open_data", "title": "OpenStreetMap", "url": "https://www.openstreetmap.org/node/10171544311", "extract": "Overpass API 2026-12-10 (ODbL)", "checked_at": TODAY}],
      "data_extracted_at": TODAY, "last_reviewed": TODAY, "osm_element": "node/10171544311", "osm_kind": "man_made=works", "classification_basis": "osm_tag",
      "area_assignment": {"method": "nearest_anchor_by_distance", "anchor": "شبرا ملكان", "distance_km": 1.9, "note": "تلقائي بالمسافة — يحتاج تأكيداً"}})
    added.append(R[-1]["id"])
# attach OSM source to Misr Spinning record (kept separate coordinates; flagged for review, not merged)
for r in R:
    if r["id"] == "b02402" and not any("162113964" in s.get("url", "") for s in r["sources"]):
        r["sources"].append({"type": "open_data", "title": "OpenStreetMap", "url": "https://www.openstreetmap.org/way/162113964", "extract": "Overpass 2026-12-10 (ODbL): landuse=industrial, name=شركة غزل. مرجع احتمالي لنفس الشركة، لم يُدمج.", "checked_at": TODAY})

# 3) verification-level fields (additive; verification_status kept untouched)
def primary(r):
    s = r["sources"][0]
    return s
for r in R:
    s = primary(r)
    over = "overture" in s["title"].lower()
    both = len({x["title"] for x in r["sources"]}) > 1
    lic = "ODbL-1.0" if "OpenStreetMap" in s["title"] else "CDLA-Permissive-2.0"
    if both: lic = "ODbL-1.0 + CDLA-Permissive-2.0"
    r["verification_level"] = 3
    r["source_name"] = s["title"]; r["source_url"] = s["url"]
    r["source_record_id"] = r.get("overture_id") or r.get("osm_element")
    r["license"] = lic
    r["imported_at"] = r.get("data_extracted_at")
    r["last_verified_at"] = None
    notes = ["مصدر مفتوح معروف، لم يؤكده صاحب المنشأة (المستوى 3)."]
    ar = r.get("area_assignment", {})
    if ar.get("method") == "nearest_anchor_by_distance": notes.append("إسناد المنطقة تلقائي بالمسافة، يحتاج تأكيداً.")
    if r.get("classification_basis") == "name": notes.append("التصنيف كمصنع مبني على الاسم فقط، لم يُتحقق من الإنتاج أو التشغيل الفعلي.")
    if r["id"] in added: notes.append("وسم OSM يذكر مصدّر منسوجات، العنوان في OSM يشير لطريق طنطا، الموقع يحتاج مراجعة."); r["verification_level"] = 4
    r["verification_notes"] = " ".join(notes)
    r["confidence_level"] = "medium" if (both or r["contact"].get("phone")) else "low"

# 4) duplicate REVIEW list (no merge)
def norm(s):
    s = uc.normalize("NFKD", s or ""); s = "".join(c for c in s if not uc.combining(c))
    for a, b in [("أ","ا"),("إ","ا"),("آ","ا"),("ى","ي"),("ة","ه")]: s = s.replace(a, b)
    return re.sub(r"\W", "", s.lower())
def hav(a,b,c,d):
    p=math.radians; x=math.sin(p(c-a)/2)**2+math.cos(p(a))*math.cos(p(c))*math.sin(p(d-b)/2)**2; return 12742*math.asin(math.sqrt(x))
cand = []; bn = collections.defaultdict(list); bp = collections.defaultdict(list)
for r in R:
    bn[norm(r["name_ar"])].append(r)
    if r["contact"].get("phone"): bp[re.sub(r"\D", "", r["contact"]["phone"])[-10:]].append(r)
seen = set()
for kind, g in (("same_name", bn), ("same_phone", bp)):
    for k, L in g.items():
        if len(L) < 2 or not k: continue
        for i in range(len(L)):
            for j in range(i+1, len(L)):
                a, b = L[i], L[j]; key = (a["id"], b["id"], kind)
                if key in seen: continue
                seen.add(key)
                ca, cb = a["location"]["coordinates"], b["location"]["coordinates"]
                d = round(hav(ca["lat"], ca["lon"], cb["lat"], cb["lon"]), 2) if ca and cb else None
                cand.append({"a": a["id"], "b": b["id"], "reason": kind, "distance_km": d, "name_a": a["name_ar"], "name_b": b["name_ar"], "status": "needs_review"})
os.makedirs(P("data/review"), exist_ok=True)
json.dump({"generated": TODAY, "policy": "لا دمج ولا حذف تلقائي. القائمة للمراجعة البشرية.", "count": len(cand), "pairs": cand}, open(P("data/review/duplicate_candidates.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)

db["metadata"]["count"] = len(R)
db["metadata"]["batch1"] = {"date": TODAY, "relabelled_factories": len(moved), "osm_added": len(added), "restore_tag": "restore-pre-batch1"}
json.dump(db, open(P("data/businesses/records.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
json.dump(cats, open(P("data/categories/categories.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("moved", len(moved), "added", added, "dup_candidates", len(cand), "total", len(R))
