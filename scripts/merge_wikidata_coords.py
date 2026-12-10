# -*- coding: utf-8 -*-
"""Merge Wikidata (CC0) coordinates into geography JSONs.
Match rule: normalized Arabic label equality (plus curated alias matches),
entity located in markaz Q12242263 via P131. No merges for uncertain names;
unmatched Wikidata items are reported as candidates only.
"""
import json, re, unicodedata, os

ROOT = os.path.join(os.environ.get("SITE_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "data/geography")
TODAY = "2026-12-09"
WD_SOURCE = "https://www.wikidata.org/"

def norm(s):
    s = unicodedata.normalize("NFKD", s or "")
    s = "".join(c for c in s if not unicodedata.combining(c))
    for a, b in [("أ", "ا"), ("إ", "ا"), ("آ", "ا"), ("ى", "ي"), ("ة", "ه")]:
        s = s.replace(a, b)
    return s.replace(" ", "")

t = open("/tmp/wd1.json").read()
rows = json.loads(t[t.find("{"):])["results"]["bindings"]
wd = []
for r in rows:
    label = r.get("itemLabelAR", {}).get("value", "")
    label = label.split("،")[0].strip()  # e.g. "العتمانية، الغربية"
    m = re.match(r"Point\(([\d.\-]+) ([\d.\-]+)\)", r["coord"]["value"])
    lon, lat = float(m.group(1)), float(m.group(2))
    wd.append({"qid": r["item"]["value"].split("/")[-1], "label": label, "lat": lat, "lon": lon})

ALIAS_MATCH = {"القيصرية": "القصيرية", "منشية طنبارة": "منشأة طنبارة",
               "منشأة الأوقاف": "منشية الأوقاف", "أبو النجا": "أبو النجاة",
               "القيراطية": "القراطية", "الأنشا": "الإنشاء", "كفر دمتنو": "كفر دمنتو"}  # wikidata label -> our canonical (official) name

def load(f):
    return json.load(open(os.path.join(ROOT, f), encoding="utf-8"))
def save(f, d):
    json.dump(d, open(os.path.join(ROOT, f), "w", encoding="utf-8"), ensure_ascii=False, indent=2)

vill = load("villages.json")
by_name = {norm(r["name_ar"]): r for r in vill["records"]}
matched, unmatched_wd, alias_used = [], [], []
for w in wd:
    n = norm(w["label"])
    rec = by_name.get(n)
    via = None
    if not rec and w["label"] in ALIAS_MATCH:
        rec = by_name.get(norm(ALIAS_MATCH[w["label"]]))
        via = ALIAS_MATCH[w["label"]]
    if rec:
        rec["coordinates"] = {"lat": round(w["lat"], 6), "lon": round(w["lon"], 6),
                              "source": "wikidata", "qid": w["qid"],
                              "url": "https://www.wikidata.org/wiki/" + w["qid"],
                              "precision": "تقريبية (مصدر ثانوي معلن)"}
        if WD_SOURCE not in rec["sources"]:
            rec["sources"].append(WD_SOURCE)
        note = "إحداثيات من Wikidata (CC0) — ثانوية، تحتاج تأكيداً ميدانياً"
        if via:
            note += f"؛ طابقت عبر صيغة الاسم في ويكي بيانات: {w['label']}"
            alias_used.append((w["label"], ALIAS_MATCH[w["label"]]))
        if note not in (rec["notes"] or ""):
            rec["notes"] = (rec["notes"] + " | " if rec["notes"] else "") + note
        matched.append(w["label"])
    else:
        unmatched_wd.append(w)

# propagate seat coordinates to units whose seat village has coords
units = load("local-units.json")
u_matched = 0
for u in units["records"]:
    rec = by_name.get(norm(u["name_ar"]))
    if rec and rec.get("coordinates"):
        u["coordinates"] = dict(rec["coordinates"])
        u_matched += 1

# center + city qids/coords
for fname, qid, lat, lon in [("center.json", "Q12242263", 31.020833, 31.133889),
                             ("city.json", "Q312723", 30.966667, 31.166667)]:
    d = load(fname)
    r = d["records"][0]
    r["coordinates"] = {"lat": lat, "lon": lon, "source": "wikidata", "qid": qid,
                        "url": "https://www.wikidata.org/wiki/" + qid,
                        "precision": "تقريبية (مصدر ثانوي معلن)"}
    if WD_SOURCE not in r["sources"]:
        r["sources"].append(WD_SOURCE)
    save(fname, d)

# neighborhoods: the two districts (official count=2; names from Wikidata secondary)
neigh = {"metadata": load("neighborhoods.json")["metadata"], "records": [
    {"id": "n001", "name_ar": "حي أول المحلة الكبرى", "name_en": None, "type": "district",
     "city": "المحلة الكبرى", "markaz": "المحلة الكبرى", "governorate": "الغربية",
     "coordinates": None, "wikidata_qid": "Q6737380",
     "sources": ["https://gharbeia.gov.eg/Pages/entity.aspx?entID=31", WD_SOURCE],
     "source_documents": [],
     "verification_status": "reported_secondary", "last_reviewed": TODAY,
     "notes": "عدد الأحياء (2) مؤكد من صفحة المحافظة؛ الاسم من Wikidata فقط. تنبيه: التسمية العربية الحالية لكيان Q6737380 هي «المنشية القديمة» وتحتاج تحققاً — لا ندمج الاسمين"},
    {"id": "n002", "name_ar": "حي ثانٍ المحلة الكبرى", "name_en": None, "type": "district",
     "city": "المحلة الكبرى", "markaz": "المحلة الكبرى", "governorate": "الغربية",
     "coordinates": None, "wikidata_qid": "Q12209540",
     "sources": ["https://gharbeia.gov.eg/Pages/entity.aspx?entID=31", WD_SOURCE],
     "source_documents": [],
     "verification_status": "reported_secondary", "last_reviewed": TODAY,
     "notes": "عدد الأحياء (2) مؤكد من صفحة المحافظة؛ الاسم من Wikidata فقط"},
]}
neigh["metadata"]["record_count"] = 2
neigh["metadata"]["notes"] = "أسماء الشياخات الـ11 غير متوفرة من أي مصدر بعد"
save("neighborhoods.json", neigh)

save("villages.json", vill)
save("local-units.json", units)
print(json.dumps({
    "wd_items": len(wd), "villages_with_coords": len(matched),
    "units_with_coords": u_matched,
    "alias_matches": alias_used,
    "unmatched_wikidata": [w["label"] + " (" + w["qid"] + ")" for w in unmatched_wd],
}, ensure_ascii=False, indent=2))
