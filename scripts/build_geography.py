# -*- coding: utf-8 -*-
"""Build the geography/ JSON set for the new Mahalla static project.
Sources: old register CSV (Wikipedia, secondary), Decision 959/2024 CSV (official),
Decision 214/2025 + 546/2025 extracts (official, embedded below after verbatim
extraction from alamiria.com texts), openadmindata candidates (secondary).
No record is invented; every record carries its source and verification status.
"""
import csv, json, os, unicodedata

ROOT = os.environ.get("SITE_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, "data", "geography")
os.makedirs(OUT, exist_ok=True)
TODAY = "2026-12-09"
WIKI_URL = "https://ar.wikipedia.org/wiki/المحلة_الكبرى_(مركز)"
D959_URL = "http://www.alamiria.com/Sec/TashTxt?id=8rcFrPlrudo%3D"
D214_URL = "http://www.alamiria.com/Sec/TashTxt?id=ndU%2F%2FKfZY7w%3D"
D546_URL = "http://www.alamiria.com/Sec/TashTxt?id=4MV%2F1qjgtuE%3D"
GHARBIA_URL = "https://gharbeia.gov.eg/Pages/entity.aspx?entID=31"
OAD_URL = "https://openadmindata.org/eg/districts/el-mahalla-el-kobra-eg1607/"
D959_DOC = "قرار محافظ الغربية 959 لسنة 2024 (23/9/2024) - الوقائع المصرية/المطابع الأميرية"
D214_DOC = "قرار محافظ الغربية 214 لسنة 2025 (10/5/2025) - الوقائع المصرية/المطابع الأميرية"
D546_DOC = "قرار وزير الإسكان 546 لسنة 2025 (12/5/2025) - الوقائع المصرية/المطابع الأميرية"

def norm(s):
    s = unicodedata.normalize("NFKD", s or "")
    s = "".join(c for c in s if not unicodedata.combining(c))
    for a, b in [("أ", "ا"), ("إ", "ا"), ("آ", "ا"), ("ى", "ي"), ("ة", "ه")]:
        s = s.replace(a, b)
    return s.replace(" ", "").replace("(", "").replace(")", "")

# ---------- Official extracts embedded verbatim from decision texts ----------
# 959/2024 hamlets (13): (unit_as_written, village_as_written_or_None, izba, alt_in_parens_or_None, first_time)
D959_IZAB = [
    ("محلة أبو على", None, "البطنية زكى", "حمدى", False),
    ("محلة حسن", "عطاف", "الأوقاف", None, False),
    ("محلة حسن", "محلة حسن", "أبو العينين قادوس", None, False),
    ("محلة حسن", "محلة حسن", "أبو خميس", None, False),
    ("محلة حسن", "محلة حسن", "السرجانى", None, False),
    ("محلة حسن", "محلة حسن", "الشيخ رمضان", None, False),
    ("محلة حسن", "محلة حسن", "الكشك", None, False),
    ("محلة حسن", "منشية الأمراء", "البواب", None, False),
    ("محلة حسن", "منشية الأمراء", "الشراكى", None, False),
    ("محلة حسن", "ميت السراج", "عبد الله خضر", None, True),
    ("محلة حسن", "منشية الأمراء", "سامح", None, False),
    ("محلة حسن", "عطاف", "الشيخ محمد يونس", None, False),
    ("محلة حسن", "محلة حسن", "جعفر", "جعفر خضر", False),
]
# 214/2025 hamlets, Mahalla rows 10-15: (unit, village, izba, alt)
D214_IZAB = [
    ("بشبيش", "أبو النجاة", "جرجس حنا شلبى", "جرجس الأسيوطى"),
    ("بشبيش", "بشبيش", "كركور ثانى", None),
    ("بشبيش", "بشبيش", "محمد بسيونى", "جنوب أبو بسيونى"),
    ("سامول", "طرينة", "جرجس", "واصف الزيادى"),
    ("صفط تراب", "صفط تراب", "أبو غنيم", "موسى نبيه"),
    ("صفط تراب", "منية شنتنا عياش", "ممتاز", "مختار بك ممتاز"),
]
# 546/2025: 4 villages with approved strategic plans, markaz Mahalla (unit not stated)
D546_VILLAGES = ["راغب الحديثة", "محب الجديدة", "الشرقية", "سيدى حمود"]

# ---------- Load old register + 959 CSV ----------
reg = list(csv.DictReader(open("/downloads/mahalla/repo/data/villages_register.csv", encoding="utf-8-sig")))
d959 = list(csv.DictReader(open("/downloads/mahalla/repo/data/official_decision_959_2024.csv", encoding="utf-8-sig")))

# ---------- Units ----------
units = []  # {name, confirmed959}
seen_u = set()
for r in reg:
    if r["type"] == "local_unit_seat":
        units.append({"name": r["name_ar"], "confirmed959": False})
        seen_u.add(norm(r["name_ar"]))

# unit-name alias from 959 izab table
UNIT_ALIASES = {"محلهابوعلي": "محلة أبو علي القنطرة"}
def canon_unit(name):
    n = norm(name)
    if n in UNIT_ALIASES:
        return UNIT_ALIASES[n]
    for u in units:
        if norm(u["name"]) == n:
            return u["name"]
    return None

villages_959 = [(r["unit"].strip(), r["village"].strip()) for r in d959]
for u, v in villages_959:
    cu = canon_unit(u)
    if cu:
        for uu in units:
            if uu["name"] == cu:
                uu["confirmed959"] = True
for u, _, _, _, _ in D959_IZAB:
    cu = canon_unit(u)
    if cu:
        for uu in units:
            if uu["name"] == cu:
                uu["confirmed959"] = True

# ---------- Villages ----------
vrecs = {}  # key: norm(village)|norm(unit) -> record
vid = [0]
def new_id(p):
    vid[0] += 1
    return f"{p}{vid[0]:03d}"

def add_village(name, unit, vtype, status, sources, docs, notes=""):
    key = norm(name) + "|" + norm(unit or "")
    if key in vrecs:
        rec = vrecs[key]
        if status == "verified_official":
            rec["verification_status"] = "verified_official"
        for s in sources:
            if s not in rec["sources"]:
                rec["sources"].append(s)
        for d in docs:
            if d not in rec["source_documents"]:
                rec["source_documents"].append(d)
        if notes and notes not in rec["notes"]:
            rec["notes"] = (rec["notes"] + " | " + notes).strip(" |")
        return rec
    rec = {
        "id": new_id("v"), "name_ar": name, "name_en": None,
        "type": vtype, "local_unit": unit, "parent_village": None,
        "markaz": "المحلة الكبرى", "governorate": "الغربية",
        "coordinates": None, "sources": list(sources), "source_documents": list(docs),
        "verification_status": status, "last_reviewed": TODAY, "notes": notes,
    }
    vrecs[key] = rec
    return rec

# official village-name mentions across decisions (for seat verification)
OFFICIAL_VILLAGE_MENTIONS = set()
for u, v in villages_959:
    OFFICIAL_VILLAGE_MENTIONS.add(norm(v.split("(")[0].strip()))
for u, v, z, alt in D214_IZAB:
    OFFICIAL_VILLAGE_MENTIONS.add(norm(v))
SEAT_DOC = {"بشبيش": (D214_URL, D214_DOC)}

# seats as main villages: verified only when the seat name itself appears in an official decision
for u in units:
    named = norm(u["name"]) in OFFICIAL_VILLAGE_MENTIONS
    srcs = [GHARBIA_URL, WIKI_URL]
    docs = []
    if norm(u["name"]) in OFFICIAL_VILLAGE_MENTIONS and u["confirmed959"]:
        srcs.append(D959_URL); docs.append(D959_DOC)
    if u["name"] in SEAT_DOC:
        srcs.append(SEAT_DOC[u["name"]][0]); docs.append(SEAT_DOC[u["name"]][1])
    add_village(u["name"], u["name"], "main_village",
                "verified_official" if named else "reported_secondary",
                srcs, docs,
                "مقر الوحدة المحلية" + ("" if named else (" - الوحدة مؤكدة رسمياً لكن اسم المقر لم يرد باسمه في القرارات المفحوصة" if u["confirmed959"] else " - اسم الوحدة والمقر من ويكيبيديا فقط ولم يردا في القرارات الرسمية المفحوصة")))
# 959 villages
for u, v in villages_959:
    cu = canon_unit(u) or u
    base = v.split("(")[0].strip()
    vtype = "main_village" if norm(base) == norm(cu) else "dependent_village"
    add_village(base, cu, vtype, "verified_official", [D959_URL], [D959_DOC],
                ("الاسم الرسمي الكامل في القرار: " + v) if "(" in v else "")
# 546 villages
for v in D546_VILLAGES:
    found = None
    for key, rec in vrecs.items():
        if key.split("|")[0] == norm(v) or norm(rec["name_ar"]) == norm(v):
            found = rec
            break
    if found:
        found["verification_status"] = "verified_official"
        if D546_URL not in found["sources"]:
            found["sources"].append(D546_URL)
        found["source_documents"].append(D546_DOC)
    else:
        add_village(v, None, "village", "verified_official", [D546_URL], [D546_DOC],
                    "وحدة محلية غير مذكورة في القرار - لم تُسند لوحدة التزاماً بعدم الإسناد بلا دليل")
# register dependents
for r in reg:
    if r["type"] != "dependent_village":
        continue
    n, pu = r["name_ar"], r["parent_unit"]
    matched = None
    for key, rec in vrecs.items():
        if key.split("|")[0] == norm(n) and (not pu or norm(rec["local_unit"] or "") == norm(pu)):
            matched = rec
            break
    if matched:
        if WIKI_URL not in matched["sources"]:
            matched["sources"].append(WIKI_URL)
    else:
        # if it is a unit seat name, it is the seat itself misassigned by Wikipedia; do not duplicate
        seat = [rec for rec in vrecs.values() if rec["type"] == "main_village" and norm(rec["name_ar"]) == norm(n)]
        if seat:
            seat[0]["notes"] = (seat[0]["notes"] + " | " if seat[0]["notes"] else "") + f"ويكيبيديا تسنده أيضاً كقرية تابعة تحت {pu} بينما هو مقر وحدة {seat[0]['local_unit']}"
            if WIKI_URL not in seat[0]["sources"]:
                seat[0]["sources"].append(WIKI_URL)
            continue
        # name-level match in another unit => conflict, keep register row flagged
        alt = [rec for key, rec in vrecs.items() if key.split("|")[0] == norm(n)]
        note = "من سجل ويكيبيديا الثانوي - يحتاج مطابقة بقائمة رسمية"
        if alt:
            note = "تعارض: ورد اسم مشابه في قرار رسمي تحت وحدة " + str(alt[0]["local_unit"]) + " بينما ويكيبيديا تضعه تحت " + str(pu)
        add_village(n, pu, "dependent_village", "reported_secondary", [WIKI_URL], [], note)

# merge register secondary rows into official records when an official decision
# carries the same village under a spelling variant in the same unit
MERGE_OFFICIAL = [
    ("أبو النجا", "بشبيش", "أبو النجاة", "بشبيش", D214_URL, D214_DOC),
    ("الأنشا", "بشبيش", "الإنشاء", "بشبيش", D959_URL, D959_DOC),
    ("منشأة الأوقاف", "البنوان", "منشية الأوقاف", "البنوان", D959_URL, D959_DOC),
    ("كفر دمتنو", "نمرة البصل", "كفر دمنتو", "نمرة البصل", D959_URL, D959_DOC),
    ("القيراطية", "الجابرية", "القراطية", "الجابرية", D959_URL, D959_DOC),
]
for reg_name, reg_unit, off_name, off_unit, url, doc in MERGE_OFFICIAL:
    key = norm(reg_name) + "|" + norm(reg_unit)
    rec = vrecs.pop(key, None)
    if rec:
        rec["name_ar"] = off_name
        rec["verification_status"] = "verified_official"
        for s in (url, WIKI_URL):
            if s not in rec["sources"]:
                rec["sources"].append(s)
        if doc not in rec["source_documents"]:
            rec["source_documents"].append(doc)
        rec["notes"] = (rec["notes"] + " | " if rec["notes"] else "") + f"دمج مع صيغة ويكيبيديا: {reg_name}"
        vrecs[norm(off_name) + "|" + norm(off_unit)] = rec

# unit-assignment conflicts where official decision overrides Wikipedia
for u, v in villages_959:
    cu = canon_unit(u) or u
    base = v.split("(")[0].strip()
    if norm(base) == norm(cu):
        continue
    for key, rec in list(vrecs.items()):
        if key.split("|")[0] == norm(base) and norm(rec["local_unit"] or "") != norm(cu):
            if norm(base) == norm(rec["local_unit"] or ""):
                continue
            if rec["type"] == "main_village" and norm(rec["name_ar"]) == norm(rec["local_unit"] or ""):
                continue
            rec["notes"] = (rec["notes"] + " | " if rec["notes"] else "") + f"ويكيبيديا أسندته إلى {rec['local_unit']} بينما القرار الرسمي يسنده إلى {cu}"
            del vrecs[key]
            rec["local_unit"] = cu
            rec["verification_status"] = "verified_official"
            if D959_URL not in rec["sources"]:
                rec["sources"].append(D959_URL)
            if D959_DOC not in rec["source_documents"]:
                rec["source_documents"].append(D959_DOC)
            vrecs[norm(base) + "|" + norm(cu)] = rec

# ---------- Hamlets ----------
hamlets = []
for u, v, z, alt, first in D959_IZAB:
    hamlets.append({
        "id": f"h{len(hamlets)+1:03d}", "name_ar": z, "name_en": None, "type": "hamlet_izba",
        "local_unit": canon_unit(u) or u, "parent_village": v, "parent_village_stated": v is not None,
        "markaz": "المحلة الكبرى", "governorate": "الغربية", "coordinates": None,
        "sources": [D959_URL], "source_documents": [D959_DOC],
        "verification_status": "verified_official", "last_reviewed": TODAY,
        "notes": ("أول مرة" if first else "تحديث الحيز") + (f" - الاسم البديل الرسمي: {alt}" if alt else ""),
    })
for u, v, z, alt in D214_IZAB:
    hamlets.append({
        "id": f"h{len(hamlets)+1:03d}", "name_ar": z, "name_en": None, "type": "hamlet_izba",
        "local_unit": canon_unit(u) or u, "parent_village": v, "parent_village_stated": True,
        "markaz": "المحلة الكبرى", "governorate": "الغربية", "coordinates": None,
        "sources": [D214_URL], "source_documents": [D214_DOC],
        "verification_status": "verified_official", "last_reviewed": TODAY,
        "notes": f"الاسم البديل الرسمي: {alt}" if alt else "",
    })

# ---------- Aliases ----------
ALIASES = [
    ("الشرقية (أحمد باشا راشد)", "الشرقية", "official_alt_name", D959_URL, "الاسم الكامل كما ورد في قرار 959/2024"),
    ("أبو النجاة", "أبو النجا", "spelling_variant", D214_URL, "ورد في قرار 214/2025 بالتاء المربوطة"),
    ("الإنشاء", "الأنشا", "spelling_variant", D959_URL, "صيغة القرار الرسمي الإنشاء"),
    ("منشية الأوقاف", "منشأة الأوقاف", "spelling_variant", D959_URL, "صيغة القرار الرسمي منشية"),
    ("طرينه", "طرينة", "spelling_variant", D959_URL, ""),
    ("القراطية", "القيراطية", "spelling_variant", D959_URL, "صيغة القرار الرسمي القراطية"),
    ("كفر الجنينة القبلى", "كفر الجنينة القبلي", "spelling_variant", D959_URL, ""),
    ("كفر دمنتو", "كفر دمتنو", "spelling_variant", D959_URL, "صيغة القرار الرسمي دمنتو"),
    ("كفر قريطنه", "كفر قريطنة", "spelling_variant", D959_URL, ""),
    ("محلة أبو على", "محلة أبو علي القنطرة", "name_variant", D959_URL, "اسم الوحدة كما ورد في جدول العزب بقرار 959/2024"),
    ("لابشيط", "الأبشيط", "possible_variant", OAD_URL, "احتمال صيغة مختلفة - غير مؤكد، لا دمج"),
    ("دمرو (دمرو خمارة)", "دمرو السادات", "possible_variant", OAD_URL, "احتمال اسم شهرة لمقر الوحدة - غير مؤكد"),
    ("دمتنو", "كفر دمتنو", "possible_duplicate", WIKI_URL, "ويكيبيديا تضع دمتنو تحت سامول وكفر دمتنو تحت نمرة البصل؛ الرسمي يؤكد كفر دمنتو تحت نمرة البصل فقط"),
    ("منشأة طنبارة", "طنبارة", "possible_duplicate", WIKI_URL, "ويكيبيديا تضع طنبارة تحت الشهيدي ومنشأة طنبارة تحت دمرو السادات؛ الرسمي يؤكد طنباره تحت الشهيدي فقط"),
    ("جرجس الأسيوطى", "جرجس حنا شلبى", "official_alt_name", D214_URL, ""),
    ("جنوب أبو بسيونى", "محمد بسيونى", "official_alt_name", D214_URL, ""),
    ("واصف الزيادى", "جرجس", "official_alt_name", D214_URL, ""),
    ("موسى نبيه", "أبو غنيم", "official_alt_name", D214_URL, ""),
    ("مختار بك ممتاز", "ممتاز", "official_alt_name", D214_URL, ""),
    ("حمدى", "البطنية زكى", "official_alt_name", D959_URL, ""),
    ("جعفر خضر", "جعفر", "official_alt_name", D959_URL, ""),
]
aliases = [{"id": f"a{i+1:03d}", "name_ar": a, "canonical_name_ar": c, "kind": k,
            "source": s, "notes": n, "last_reviewed": TODAY} for i, (a, c, k, s, n) in enumerate(ALIASES)]

# ---------- Write files ----------
def meta(title, count):
    return {"title": title, "project": "mahalla-guide-static", "generated_at": TODAY,
            "record_count": count,
            "disclaimer": "بيانات قيد التحقق. حالة التحقق مذكورة لكل سجل. لا تعتبر قائمة إدارية نهائية."}

def dump(fname, title, recs):
    with open(os.path.join(OUT, fname), "w", encoding="utf-8") as f:
        json.dump({"metadata": meta(title, len(recs)), "records": recs}, f, ensure_ascii=False, indent=2)

urecs = [{"id": f"u{i+1:03d}", "name_ar": u["name"], "name_en": None, "type": "local_unit",
          "markaz": "المحلة الكبرى", "governorate": "الغربية", "coordinates": None,
          "sources": [GHARBIA_URL, WIKI_URL] + ([D959_URL] if u["confirmed959"] else []),
          "source_documents": [D959_DOC] if u["confirmed959"] else [],
          "verification_status": "verified_official" if u["confirmed959"] else "reported_secondary",
          "last_reviewed": TODAY,
          "notes": "العدد الرسمي 16 وحدة مؤكد من gharbeia.gov.eg" + ("" if u["confirmed959"] else " - الاسم من ويكيبيديا فقط ولم يرد في القرارات المفحوصة")} for i, u in enumerate(units)]

dump("governorate.json", "محافظة الغربية", [{
    "id": "gov-gharbia", "name_ar": "الغربية", "name_en": "Gharbia", "type": "governorate",
    "coordinates": None, "sources": [GHARBIA_URL], "source_documents": [],
    "verification_status": "verified_official", "last_reviewed": TODAY, "notes": ""}])
dump("center.json", "مركز المحلة الكبرى", [{
    "id": "c-mahalla", "name_ar": "المحلة الكبرى (مركز)", "name_en": "El-Mahalla El-Kubra Markaz",
    "type": "markaz", "governorate": "الغربية", "coordinates": None,
    "sources": [GHARBIA_URL], "source_documents": [],
    "verification_status": "verified_official", "last_reviewed": TODAY,
    "notes": "الأرقام الرسمية من gharbeia.gov.eg: 16 وحدة محلية، 58 قرية (16 رئيسية + 42 تابعة)، 352 عزبة، حيّان، 11 شياخة"}])
dump("city.json", "مدينة المحلة الكبرى", [{
    "id": "city-mahalla", "name_ar": "المحلة الكبرى (مدينة)", "name_en": "El-Mahalla El-Kubra City",
    "type": "city", "markaz": "المحلة الكبرى", "governorate": "الغربية", "coordinates": None,
    "sources": [GHARBIA_URL], "source_documents": [],
    "verification_status": "verified_official", "last_reviewed": TODAY,
    "notes": "حيّان و11 شياخة حسب gharbeia.gov.eg؛ أسماء الأحياء والشياخات غير متوفرة من مصدر رسمي حتى الآن. يوجد تعارض غير محسوم حول عدد الأحياء (2 مقابل 3) بين الصفحة الرسمية والأخبار الصحفية"}])
dump("local-units.json", "الوحدات المحلية (16)", urecs)
dump("villages.json", "القرى", sorted(vrecs.values(), key=lambda r: r["id"]))
dump("hamlets.json", "العزب المؤكدة رسمياً", hamlets)
dump("neighborhoods.json", "الأحياء والشياخات", [])
dump("localities.json", "التجمعات السكانية", [])
dump("aliases.json", "الأسماء البديلة", aliases)

stats = {
    "units_total": len(urecs),
    "units_confirmed_959": sum(1 for u in units if u["confirmed959"]),
    "villages_total": len(vrecs),
    "villages_verified_official": sum(1 for r in vrecs.values() if r["verification_status"] == "verified_official"),
    "villages_secondary": sum(1 for r in vrecs.values() if r["verification_status"] == "reported_secondary"),
    "villages_no_unit": [r["name_ar"] for r in vrecs.values() if not r["local_unit"]],
    "hamlets_official": len(hamlets),
    "hamlets_without_parent_village": [h["name_ar"] for h in hamlets if not h["parent_village"]],
    "aliases": len(aliases),
    "main_villages": sum(1 for r in vrecs.values() if r["type"] == "main_village"),
    "dependent_villages": sum(1 for r in vrecs.values() if r["type"] == "dependent_village"),
}
print(json.dumps(stats, ensure_ascii=False, indent=2))
