# -*- coding: utf-8 -*-
"""Automated checks (PHASE 14, v1): data integrity + internal link crawl + duplicate detection.
Run: python3 tests/validate.py — exits non-zero on any failure."""
import html as _html, json, os, re, sys, unicodedata

ROOT = os.environ.get("SITE_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
fails = []

def check(ok, msg):
    if not ok:
        fails.append(msg)

# ---- 1. data JSONs parse + required fields ----
geo_files = ["governorate", "center", "city", "local-units", "villages", "hamlets",
             "neighborhoods", "localities", "aliases"]
data = {}
for f in geo_files:
    p = os.path.join(ROOT, "data", "geography", f + ".json")
    try:
        d = json.load(open(p, encoding="utf-8"))
        data[f] = d["records"]
        check("records" in d and "metadata" in d, f"{f}: missing top-level keys")
    except Exception as ex:
        check(False, f"{f}.json: {ex}")
        data[f] = []
cats = json.load(open(os.path.join(ROOT, "data", "categories", "categories.json"), encoding="utf-8"))["records"]
json.load(open(os.path.join(ROOT, "data", "search-index.json"), encoding="utf-8"))

# required per-record fields (master prompt §4)
REQ = ["id", "name_ar", "verification_status", "last_reviewed", "sources"]
for coll in ["local-units", "villages", "hamlets", "neighborhoods"]:
    for r in data[coll]:
        for k in REQ:
            check(k in r, f"{coll}/{r.get('id','?')}: missing {k}")
        check(r.get("sources"), f"{coll}/{r['id']}: no source")

# statuses within allowed sets
GEO_STATUS = {"verified_official", "reported_secondary", "unverified"}
for coll in ["local-units", "villages", "hamlets", "neighborhoods"]:
    for r in data[coll]:
        check(r["verification_status"] in GEO_STATUS, f"{coll}/{r['id']}: bad status {r['verification_status']}")

# no duplicate names within a unit (normalized)
def norm(s):
    s = unicodedata.normalize("NFKD", s or "")
    s = "".join(c for c in s if not unicodedata.combining(c))
    for a, b in [("أ", "ا"), ("إ", "ا"), ("آ", "ا"), ("ى", "ي"), ("ة", "ه")]:
        s = s.replace(a, b)
    return s.replace(" ", "")
seen = {}
for r in data["villages"]:
    key = (norm(r["name_ar"]), norm(r.get("local_unit") or ""))
    check(key not in seen, f"villages: duplicate {r['name_ar']} in {r.get('local_unit')}")
    seen[key] = r["id"]

# village -> unit referential integrity
unit_names = {u["name_ar"] for u in data["local-units"]}
for r in data["villages"]:
    if r.get("local_unit"):
        check(r["local_unit"] in unit_names, f"villages/{r['id']}: unknown unit {r['local_unit']}")
for h in data["hamlets"]:
    if h.get("local_unit"):
        check(h["local_unit"] in unit_names, f"hamlets/{h['id']}: unknown unit {h['local_unit']}")

# coordinates sane (Egypt bounding box) when present
for r in data["villages"]:
    c = r.get("coordinates")
    if c:
        check(29.5 < c["lat"] < 32.5 and 29.5 < c["lon"] < 33.0, f"villages/{r['id']}: coords out of range")

# categories: unique slugs, non-empty subs
slugs = [c["slug"] for c in cats]
check(len(slugs) == len(set(slugs)), "categories: duplicate slug")
for c in cats:
    check(c["subcategories"], f"category {c['slug']}: empty subcategories")

# ---- 2. internal link crawl over generated HTML ----
html_files = []
for base, _, files in os.walk(ROOT):
    if "/assets" in base or "/data" in base or "/docs" in base or "/scripts" in base or "/tests" in base or "/.git" in base:
        continue
    for fn in files:
        if fn.endswith(".html"):
            html_files.append(os.path.join(base, fn))
check(len(html_files) >= 75, f"expected >=75 html pages, found {len(html_files)}")

ALLOWED_EXT = re.compile(r"^https?://(www\.daleelelmahalla\.com|www\.openstreetmap\.org|openstreetmap\.org|overturemaps\.org|unpkg\.com|tile\.openstreetmap\.org|www\.wikidata\.org|gharbeia\.gov\.eg|ar\.wikipedia\.org|www\.alamiria\.com|openadmindata\.org|www\.google\.com/maps/search/|schema\.org|github\.com/mahalla-guide/mahalla-guide\.github\.io|wa\.me/|www\.facebook\.com/sharer|t\.me/share|twitter\.com/intent|x\.com/intent|www\.linkedin\.com/sharing|icpqzsemkqnelijqzllh\.supabase\.co/storage/v1/object/public/blog-images/|icpqzsemkqnelijqzllh\.supabase\.co/storage/v1/object/public/business-images/)")
# Business contact links (website/facebook/whatsapp) are declared record data:
# allow exactly the http/https URLs stored in records.json contact fields
# (plus wa.me/<digits> derived from a stored whatsapp number), nothing else.
CONTACT_URLS = set()
try:
    for _r in json.load(open(os.path.join(ROOT, "data/businesses/records.json"), encoding="utf-8"))["records"]:
        _c = _r.get("contact") or {}
        for _k in ("website", "facebook", "whatsapp"):
            _v = _c.get(_k)
            if isinstance(_v, str) and re.match(r"^https?://[^/\s]+", _v.strip()):
                CONTACT_URLS.add(_v.strip())
        _wa = re.sub(r"\D", "", str(_c.get("whatsapp") or ""))
        if _wa:
            if _wa.startswith("00"): _wa = _wa[2:]
            if len(_wa) == 11 and _wa.startswith("01"): _wa = "20" + _wa[1:]
            CONTACT_URLS.add(f"https://wa.me/{_wa}")
except Exception:
    pass
for hf in html_files:
    # 404.html uses root-absolute links (correct on GitHub Pages at any depth); skip it in the file-path crawl
    if os.path.basename(hf) == "404.html":
        continue
    txt = open(hf, encoding="utf-8").read()
    for m in re.finditer(r'(?:href|src)="([^"#]+)"', txt):
        url = m.group(1)
        if url.startswith(("http://", "https://")):
            check(bool(ALLOWED_EXT.match(url)) or _html.unescape(url) in CONTACT_URLS, f"{os.path.relpath(hf, ROOT)}: unexpected external {url[:60]}")
            continue
        if url.startswith(("mailto:", "tel:", "javascript:")):
            continue
        target = url.split("#")[0].split("?")[0]  # cache-busting ?v= is not part of the file path
        if not target:
            continue
        p = os.path.normpath(os.path.join(os.path.dirname(hf), target))
        if os.path.isdir(p):
            p = os.path.join(p, "index.html")
        check(os.path.exists(p), f"{os.path.relpath(hf, ROOT)}: broken link {url}")

# ---- 3. no placeholder/lorem text ----
for hf in html_files:
    # 404.html uses root-absolute links (correct on GitHub Pages at any depth); skip it in the file-path crawl
    if os.path.basename(hf) == "404.html":
        continue
    txt = open(hf, encoding="utf-8").read().lower()
    for bad in ["lorem", "placeholder.com", "via.placeholder", "dummyimage", "placehold.it"]:
        check(bad not in txt, f"{os.path.relpath(hf, ROOT)}: placeholder text {bad}")

print(json.dumps({"html_pages": len(html_files), "checks_failed": len(fails)}, ensure_ascii=False))
for f in fails[:40]:
    print("FAIL:", f)
# ---------- business records integrity (Phase 10) ----------
BP = os.path.join(ROOT, "data/businesses/records.json")
if os.path.exists(BP):
    recs = json.load(open(BP, encoding="utf-8"))["records"]
    cats = {c["slug"] for c in json.load(open(os.path.join(ROOT, "data/categories/categories.json"), encoding="utf-8"))["records"]}
    subs = {x["slug"] for c in json.load(open(os.path.join(ROOT, "data/categories/categories.json"), encoding="utf-8"))["records"] for x in c.get("subcategories", [])}
    vids = {v["id"] for v in json.load(open(os.path.join(ROOT, "data/geography/villages.json"), encoding="utf-8"))["records"]}
    ids = set()
    STATUSES = {"VERIFIED", "PUBLISHED", "PENDING", "INCOMPLETE", "UNVERIFIED", "REJECTED"}
    for r in recs:
        for f in ("id", "slug", "name_ar", "category_slug", "location", "verification_status", "sources", "data_extracted_at", "last_reviewed"):
            check(f in r and r[f] is not None, f"business {r.get('id')}: missing {f}")
        check(re.match(r"^b[0-9]{5}$", r["id"]) is not None, f"business {r['id']}: bad id pattern")
        check(r["id"] not in ids, f"business {r['id']}: duplicate id"); ids.add(r["id"])
        check(r["verification_status"] in STATUSES, f"business {r['id']}: bad status {r['verification_status']}")
        check(r["category_slug"] in cats, f"business {r['id']}: unknown sector {r['category_slug']}")
        check(r.get("subcategory_slug") is None or r["subcategory_slug"] in subs, f"business {r['id']}: unknown subcategory")
        check(isinstance(r["sources"], list) and len(r["sources"]) >= 1 and all(s.get("url") for s in r["sources"]), f"business {r['id']}: needs >=1 sourced url")
        vid = r["location"].get("village_id")
        check(vid is None or vid in vids, f"business {r['id']}: unknown village {vid}")
        c = r["location"].get("coordinates")
        if c:
            check(29.5 <= c["lat"] <= 32.5 and 29.5 <= c["lon"] <= 33.0, f"business {r['id']}: coords out of region")
            check(bool(c.get("source")), f"business {r['id']}: coords without source")
    check(True, "")
print("business_records_checked")

sys.exit(1 if fails else 0)
