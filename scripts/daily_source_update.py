# -*- coding: utf-8 -*-
"""Daily source update: OpenStreetMap -> review proposals in Supabase.

Once a day this fetches named POIs from OpenStreetMap (Overpass API) for the
Mahalla El-Kubra area, compares them with the published directory
(data/businesses/records.json + contributions), and inserts genuinely NEW
POIs into Supabase public.requests, source='daily_osm'. Standing rule
(Yusuf, 2026-12-27, scripts/auto_approve.py): a proposal carrying an
Egyptian mobile is auto-approved («معتمد للنشر») at insert time when the
publish-bridge conversion check passes with no conflict/duplicate, and the
run summary reports it; everything else stays «جديد» for admin review.
Either way the existing publish bridge publishes and live-verifies.

Existing OSM records that changed (name/phone/kind) or stopped appearing in
the extract are reported only; published data is never auto-edited.

Anti-duplication (Yusuf's rule: never propose the same activity twice).
A POI is skipped, with a reported reason, when ANY condition matches:
already_in_directory (same OSM element published), already_proposed (an
existing request in any status carries that OSM element id), duplicate_name
(normalized name matches a directory record OR an existing request),
duplicate_phone (normalized phone matches a directory record or an existing
request), duplicate_nearby (within 150 m of a directory record / existing
request / earlier candidate in this run AND the name is similar). Proximity
alone never blocks: two distinct mosques 105 m apart in Ezbet Barakat must
both be proposable, so the nearby rule requires name similarity too.
Candidates accepted earlier in the same run join every index, so one run
cannot propose the same activity twice either. A database partial unique
index (migration 006) is the final guarantee against races/retries; a
unique-violation on insert is treated as already_proposed, not a crash.

Proposals per run are capped (default 20, deterministic element order) so
the dashboard is never flooded; the remainder is counted in the report and
picked up by later runs (already-proposed elements are deduped).

Secrets come from the environment only (SUPABASE_URL,
SUPABASE_SERVICE_ROLE_KEY), same handling as publish_bridge.py. Without
them a real run exits 0 with a notice and changes nothing. --dry-run
fetches, compares and reports without inserting (and without needing
secrets, though request-level dedupe is then skipped and noted).

A failed Overpass fetch exits non-zero and inserts nothing: partial data
must never become proposals. See docs/DAILY_UPDATE.md.
"""
import argparse, datetime, hashlib, json, math, os, re, sys, time
import unicodedata, urllib.error, urllib.parse, urllib.request

ROOT = os.environ.get("SITE_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
OVERPASS_URL = os.environ.get("OVERPASS_URL", "https://overpass-api.de/api/interpreter")
# Public global Overpass instances (OSM wiki). The daily run on 2026-12-29
# failed at the fetch step against the single default endpoint, so a
# transient 429/5xx/timeout on one instance now falls through to the next
# instead of losing the whole day. OVERPASS_URLS (comma-separated) or a
# single OVERPASS_URL override the list.
OVERPASS_URLS = tuple(
    u.strip() for u in os.environ.get("OVERPASS_URLS", "").split(",") if u.strip()
) or ((OVERPASS_URL,) if os.environ.get("OVERPASS_URL") else (
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
    "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
))
USER_AGENT = "mahalla-guide daily-source-update (https://www.daleelelmahalla.com; contact via site)"
CITY_ANCHOR = ("مدينة المحلة الكبرى", 30.9685, 31.1636, "city", None)
MAX_DISTANCE_KM = 6.0          # same scope rule as scripts/build_businesses.py
BBOX_MARGIN_LAT = 0.07         # ~7.8 km around the outermost anchors
BBOX_MARGIN_LON = 0.08
DEFAULT_CAP = 20
NEW_STATUS = "جديد"
SOURCE = "daily_osm"
OSM_ELEMENT_KEY = "معرف عنصر OpenStreetMap"
COORDS_KEY = "إحداثيات"
NEARBY_M = 150.0
PHONE_KEYS = ("رقم هاتف النشاط", "رقم هاتف النشاط (اختياري)", "رقم الهاتف", "phone")
# Generic words that do not distinguish one activity from another; a nearby
# name match must share at least one token outside this set.
_GENERIC_RAW = ("مسجد المسجد صيدلية مطعم كافيه مقهى محل سوبر ماركت مدرسة مستشفى "
                "عيادة محطة بنزين وقود ورشة مكتب شركة مركز سنتر عزبة قرية الكبير "
                "الكبرى الجديدة الجديد الأهلي العام").split()


# Sector mapping replicated from scripts/build_businesses.py KIND_MAP (that
# script runs its whole build on import, so it cannot be imported here).
# Keep the two in sync: osm kind -> (sector_slug, subcategory_slug or None).
KIND_MAP = {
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
KIND_KEYS = ("amenity", "shop", "office", "leisure", "tourism")


def norm(s):
    """Same normalization as publish_bridge.norm (Arabic-insensitive compare)."""
    s = unicodedata.normalize("NFKD", str(s or ""))
    s = "".join(c for c in s if not unicodedata.combining(c))
    for a, b in [("أ", "ا"), ("إ", "ا"), ("آ", "ا"), ("ى", "ي"), ("ة", "ه"), ("ؤ", "و"), ("ئ", "ي")]:
        s = s.replace(a, b)
    return re.sub(r"[\s\-_،,./()]+", "", s.lower())


def digits(s):
    return re.sub(r"\D", "", str(s or ""))


def phone_key(s):
    """Normalize an Egyptian phone for comparison: +20/0020/0 prefixes and
    spacing must not hide that two writings are the same number."""
    d = digits(s)
    if d.startswith("0020"):
        d = d[4:]
    elif d.startswith("20") and len(d) > 10:
        d = d[2:]
    return d.lstrip("0")


def name_tokens(s):
    return {norm(w) for w in re.split(r"[\s\-_،,./()]+", str(s or "")) if norm(w)}


GENERIC_TOKENS = {norm(w) for w in _GENERIC_RAW}


def similar_name(a, b):
    """Strong name similarity for the nearby rule: containment of the
    normalized names, or token overlap >= 0.6 sharing a distinctive token.
    «المسجد الكبير بعزبة بركات» vs «مسجد عزبة محمد بركات» is NOT similar
    (only the place token is shared), so distinct nearby mosques pass."""
    na, nb = norm(a), norm(b)
    if not na or not nb:
        return False
    if na == nb:
        return True
    if min(len(na), len(nb)) >= 6 and (na in nb or nb in na):
        return True
    ta, tb = name_tokens(a), name_tokens(b)
    if not ta or not tb:
        return False
    shared = ta & tb
    if not (shared - GENERIC_TOKENS):
        return False
    return len(shared) / len(ta | tb) >= 0.6


def parse_coords(value):
    """Payload «إحداثيات» is "lat,lon"; tolerate dict/list forms too."""
    try:
        if isinstance(value, dict):
            return float(value["lat"]), float(value["lon"])
        if isinstance(value, (list, tuple)) and len(value) == 2:
            return float(value[0]), float(value[1])
        parts = str(value or "").replace(";", ",").split(",")
        if len(parts) == 2:
            return float(parts[0]), float(parts[1])
    except (TypeError, ValueError, KeyError):
        pass
    return None


def load_json(rel, default=None):
    p = os.path.join(ROOT, rel)
    if not os.path.exists(p):
        return default
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def hav(a, b, c, d):
    R = 6371.0
    p1, p2 = math.radians(a), math.radians(c)
    dp, dl = math.radians(c - a), math.radians(d - b)
    x = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * R * math.asin(math.sqrt(x))


def fetch_admin_village_anchors():
    """Admin-added villages (migration 010) with coordinates join the
    anchors even before a publish run merges them into villages.json.
    Graceful: no secrets / table missing -> no extra anchors."""
    url, key = supabase_env()
    if not url or not key:
        return []
    try:
        q = urllib.parse.urlencode({
            "select": "id,name_ar,lat,lon",
            "is_active": "eq.true", "lat": "not.is.null", "lon": "not.is.null"})
        _, rows = supabase_request("GET", f"/rest/v1/admin_villages?{q}")
    except Exception:
        return []
    return [(r["name_ar"], r["lat"], r["lon"], "village", r["id"])
            for r in rows or [] if r.get("lat") is not None and r.get("lon") is not None]


def anchors():
    villages = load_json("data/geography/villages.json", {"records": []})["records"]
    out = [(v["name_ar"], v["coordinates"]["lat"], v["coordinates"]["lon"], "village", v["id"])
           for v in villages if v.get("coordinates")]
    known = {a[4] for a in out}
    out += [a for a in fetch_admin_village_anchors() if a[4] not in known]
    out.append(CITY_ANCHOR)
    return out


def bbox(anchor_list):
    lats = [a[1] for a in anchor_list]
    lons = [a[2] for a in anchor_list]
    return (min(lats) - BBOX_MARGIN_LAT, min(lons) - BBOX_MARGIN_LON,
            max(lats) + BBOX_MARGIN_LAT, max(lons) + BBOX_MARGIN_LON)


def overpass_query(bb):
    south, west, north, east = bb
    parts = []
    for key in KIND_KEYS:
        values = sorted({k.split("=", 1)[1] for k in KIND_MAP if k.startswith(key + "=")})
        regex = "^(" + "|".join(values) + ")$"
        parts.append(f'nwr["name"]["{key}"~"{regex}"]({south},{west},{north},{east});')
    return "[out:json][timeout:120];\n(\n" + "\n".join(parts) + "\n);\nout center tags;"


def fetch_overpass(bb, urls=None, sleep=time.sleep):
    """Fetch from Overpass, falling through public mirrors on failure.

    Each endpoint gets two attempts on transient errors (429/502/503/504,
    network, timeout, malformed or runtime-error payloads); every failure
    is logged with its endpoint and reason so a failed run is diagnosable
    from the Actions log alone. Raises RuntimeError only when every
    endpoint failed, so the caller exits non-zero without inserting
    anything from partial data."""
    data = urllib.parse.urlencode({"data": overpass_query(bb)}).encode("utf-8")
    errors = []
    for url in (urls or OVERPASS_URLS):
        for attempt in (1, 2):
            req = urllib.request.Request(
                url, data=data, method="POST",
                headers={"User-Agent": USER_AGENT,
                         "Content-Type": "application/x-www-form-urlencoded"})
            try:
                with urllib.request.urlopen(req, timeout=180) as resp:
                    payload = json.loads(resp.read().decode("utf-8"))
                remark = str(payload.get("remark") or "")
                if "error" in remark.lower() or not isinstance(payload.get("elements"), list):
                    raise RuntimeError(f"Overpass remark: {remark or 'no elements'}")
                if errors:
                    print(f"Overpass: {url} succeeded after {len(errors)} failed attempt(s)",
                          file=sys.stderr)
                return payload
            except urllib.error.HTTPError as ex:
                last = f"{url} HTTP {ex.code}"
                retryable = ex.code in (429, 502, 503, 504)
            except Exception as ex:  # network, timeout, bad JSON, remark
                last = f"{url} {ex}"
                retryable = True
            errors.append(last)
            print(f"Overpass attempt failed: {last}", file=sys.stderr)
            if not retryable:
                break
            if attempt == 1:
                sleep(30)
    raise RuntimeError("Overpass fetch failed on all endpoints: " + "; ".join(errors))

def poi_kind(tags):
    for key in KIND_KEYS:
        kind = f"{key}={tags.get(key)}"
        if kind in KIND_MAP:
            return kind
    return None


def parse_overpass(data):
    """Overpass JSON -> POI dicts (named, mapped kind, with coordinates)."""
    pois, skipped = [], {"unnamed": 0, "unmapped": 0, "no_coords": 0}
    for el in data.get("elements", []):
        tags = el.get("tags") or {}
        name = (tags.get("name:ar") or tags.get("name") or "").strip()
        if not name:
            skipped["unnamed"] += 1
            continue
        kind = poi_kind(tags)
        if not kind:
            skipped["unmapped"] += 1
            continue
        lat = el.get("lat", (el.get("center") or {}).get("lat"))
        lon = el.get("lon", (el.get("center") or {}).get("lon"))
        if lat is None or lon is None:
            skipped["no_coords"] += 1
            continue
        pois.append({
            "element": f"{el.get('type')}/{el.get('id')}",
            "name": name,
            "kind": kind,
            "lat": lat, "lon": lon,
            "phone": (tags.get("phone") or tags.get("contact:phone") or "").strip() or None,
            "website": (tags.get("website") or tags.get("contact:website") or "").strip() or None,
            "tags": tags,
        })
    # Deterministic order so the per-run cap is stable across runs.
    pois.sort(key=lambda p: (p["element"].split("/")[0],
                             int(p["element"].split("/")[1]) if p["element"].split("/")[1].isdigit() else 0))
    return pois, skipped


def nearest_anchor(poi, anchor_list):
    best = min(anchor_list, key=lambda a: hav(poi["lat"], poi["lon"], a[1], a[2]))
    return best, hav(poi["lat"], poi["lon"], best[1], best[2])


def subcategory_names():
    cats = load_json("data/categories/categories.json", {"records": []})["records"]
    return {x["slug"]: x["name_ar"] for c in cats for x in c.get("subcategories", [])}


def address_text(poi, anchor):
    tags = poi["tags"]
    parts = [tags.get(k, "").strip() for k in
             ("addr:housenumber", "addr:street", "addr:suburb", "addr:city")]
    parts = [p for p in parts if p]
    if parts:
        return "، ".join(parts)
    # No address in OSM: say so honestly instead of inventing one. The
    # reviewer confirms the real address before approval.
    area = "مدينة المحلة الكبرى" if anchor[3] == "city" else f"قرية {anchor[0]}"
    return f"{area} (لا عنوان مفصل في OpenStreetMap — الإسناد تلقائي بأقرب نقطة ويحتاج تأكيداً)"


def proposal_payload(poi, anchor, dist_km, sub_names, today):
    sector, sub = KIND_MAP[poi["kind"]]
    osm_url = f"https://www.openstreetmap.org/{poi['element']}"
    payload = {
        "اسم النشاط": poi["name"],
        "القطاع": sector,
        "المنطقة": "city-mahalla" if anchor[3] == "city" else anchor[4],
        "العنوان بالتفصيل": address_text(poi, anchor),
        # Public description never names the data source (admin-only,
        # 2026-12-30); source + OSM link stay in the admin payload fields.
        "وصف مختصر للنشاط": "نشاط في مدينة المحلة الكبرى وقراها.",
        "مصدر البيانات": f"OpenStreetMap ({poi['kind']})",
        OSM_ELEMENT_KEY: poi["element"],
        "رابط OpenStreetMap": osm_url,
        "تاريخ الاستخراج": today,
        COORDS_KEY: f"{poi['lat']:.7f},{poi['lon']:.7f}",
        "إسناد المنطقة": (f"تلقائي بأقرب نقطة موسومة ({anchor[0]}، {dist_km:.1f} كم) "
                          "— يحتاج تأكيداً قبل الاعتماد"),
    }
    if sub and sub in sub_names:
        payload["التخصص"] = sub_names[sub]
    else:
        payload["التخصص"] = "أخرى"
        payload["اكتب التخصص"] = f"تصنيف OpenStreetMap: {poi['kind']}"
    if poi["phone"]:
        payload["رقم هاتف النشاط"] = poi["phone"]
        # The number is already public in OSM (ODbL); the reviewer can flip
        # this to «لا» in the dashboard before approving.
        payload["موافقة نشر رقم الهاتف"] = "نعم"
        payload["ملاحظة مصدر الهاتف"] = ("الرقم منشور أصلاً في OpenStreetMap (بيانات عامة)؛ "
                                          "راجعه وغيّر موافقة النشر إلى «لا» إن لزم قبل الاعتماد")
    else:
        payload["موافقة نشر رقم الهاتف"] = "لا"
    if poi["website"] and re.match(r"https?://", poi["website"]):
        payload["الموقع أو صفحة فيسبوك"] = poi["website"]
    return payload


def request_no_for(element, today):
    digest = hashlib.md5(element.encode("utf-8")).hexdigest().upper()
    suffix = re.sub(r"[^A-Z0-9]", "", digest)[:5]
    return f"MG-{today.replace('-', '')}-{suffix}"


def _request_name(req):
    payload = req.get("payload") or {}
    return (req.get("business_name") or payload.get("اسم النشاط") or "").strip()


def _request_phone(req):
    payload = req.get("payload") or {}
    for k in PHONE_KEYS:
        if payload.get(k):
            return payload[k]
    return None


def classify(pois, records, contributions, existing_requests, anchor_list,
             cap, today, sub_names=None):
    """Compare fetched POIs with the directory. Pure/offline-testable.

    Anti-duplication: a POI matching ANY of already_in_directory /
    already_proposed / duplicate_name / duplicate_phone / duplicate_nearby
    is skipped with that reason in report["duplicates"]; it is never
    inserted. Accepted candidates join the indexes immediately, so the
    same activity cannot be proposed twice within one run either.
    Returns (report, proposals); proposals are capped request rows."""
    sub_names = sub_names if sub_names is not None else subcategory_names()
    directory = list(records) + list(contributions)
    by_element = {r["osm_element"]: r for r in directory if r.get("osm_element")}

    # Indexes over directory records AND existing requests (any status:
    # a rejected proposal must not come back under a new element either).
    name_index, phone_index, geo_index = {}, {}, []

    def index_entry(name, phone, coords, ref, kind=None, sub=None):
        if name and norm(name):
            name_index.setdefault(norm(name), ref)
        pk = phone_key(phone)
        if pk:
            phone_index.setdefault(pk, ref)
        if coords:
            geo_index.append({"name": name, "lat": coords[0], "lon": coords[1],
                              "ref": ref, "kind": kind, "sub": sub})

    for r in directory:
        coords = parse_coords((r.get("location") or {}).get("coordinates"))
        index_entry(r.get("name_ar"), (r.get("contact") or {}).get("phone"),
                    coords, {"type": "directory", "id": r.get("id"),
                             "name": r.get("name_ar")},
                    kind=r.get("osm_kind"), sub=r.get("subcategory_slug"))
    proposed_elements = {}
    for req in existing_requests or []:
        payload = req.get("payload") or {}
        el = payload.get(OSM_ELEMENT_KEY)
        if el:
            proposed_elements[el] = req
        index_entry(_request_name(req), _request_phone(req),
                    parse_coords(payload.get(COORDS_KEY)),
                    {"type": "request", "id": req.get("request_no"),
                     "name": _request_name(req)})

    report = {
        "fetched": len(pois), "in_scope": 0, "out_of_scope": 0,
        "already_in_directory": 0, "already_proposed": 0,
        "duplicates": [], "possible_duplicates": [], "new_candidates": 0,
        "proposals": [], "remainder_over_cap": 0,
        "changed": [], "missing_from_extract": [],
    }

    def skip_duplicate(poi, reason, ref, distance_m=None):
        entry = {"element": poi["element"], "name": poi["name"],
                 "reason": reason, "matches_type": ref.get("type"),
                 "matches_id": ref.get("id"), "matches_name": ref.get("name")}
        if distance_m is not None:
            entry["distance_m"] = round(distance_m)
        report["duplicates"].append(entry)
        # Back-compat: name duplicates were reported under this key.
        if reason == "duplicate_name":
            report["possible_duplicates"].append(entry)

    candidates = []
    seen_elements = set()
    for poi in pois:
        if poi["element"] in seen_elements:
            continue
        seen_elements.add(poi["element"])
        anchor, dist = nearest_anchor(poi, anchor_list)
        existing = by_element.get(poi["element"])
        if existing:
            report["already_in_directory"] += 1
            changes = {}
            if norm(existing.get("name_ar")) != norm(poi["name"]):
                changes["name"] = {"directory": existing.get("name_ar"), "osm": poi["name"]}
            if phone_key(poi["phone"]) != phone_key((existing.get("contact") or {}).get("phone")):
                changes["phone"] = {"directory": (existing.get("contact") or {}).get("phone"),
                                    "osm": poi["phone"]}
            if existing.get("osm_kind") and existing["osm_kind"] != poi["kind"]:
                changes["kind"] = {"directory": existing["osm_kind"], "osm": poi["kind"]}
            if changes:
                report["changed"].append({"id": existing.get("id"), "element": poi["element"],
                                           "name_ar": existing.get("name_ar"), "changes": changes})
            continue
        if dist > MAX_DISTANCE_KM:
            report["out_of_scope"] += 1
            continue
        report["in_scope"] += 1
        if poi["element"] in proposed_elements:
            report["already_proposed"] += 1
            continue
        ref = name_index.get(norm(poi["name"]))
        if ref:
            skip_duplicate(poi, "duplicate_name", ref)
            continue
        pk = phone_key(poi["phone"])
        if pk and pk in phone_index:
            skip_duplicate(poi, "duplicate_phone", phone_index[pk])
            continue
        nearby = None
        for g in geo_index:
            d_m = hav(poi["lat"], poi["lon"], g["lat"], g["lon"]) * 1000
            if d_m <= NEARBY_M and similar_name(poi["name"], g["name"]):
                nearby = (g, d_m)
                break
        if nearby:
            skip_duplicate(poi, "duplicate_nearby", nearby[0]["ref"], nearby[1])
            continue
        candidates.append((poi, anchor, dist))
        # Join the indexes now: no second proposal of this activity in-run.
        sector, sub = KIND_MAP[poi["kind"]]
        index_entry(poi["name"], poi["phone"], (poi["lat"], poi["lon"]),
                    {"type": "candidate", "id": poi["element"], "name": poi["name"]},
                    kind=poi["kind"], sub=sub)

    # Existing OSM records that no longer appear: report only, never delete.
    for element, r in sorted(by_element.items()):
        if element not in seen_elements:
            report["missing_from_extract"].append(
                {"id": r.get("id"), "element": element, "name_ar": r.get("name_ar")})

    report["new_candidates"] = len(candidates)
    proposals = []
    for poi, anchor, dist in candidates[:cap]:
        row = {
            "request_no": request_no_for(poi["element"], today),
            "business_name": poi["name"],
            "status": NEW_STATUS,
            "source": SOURCE,
            "payload": proposal_payload(poi, anchor, dist, sub_names, today),
        }
        proposals.append(row)
        report["proposals"].append({"request_no": row["request_no"],
                                     "element": poi["element"], "name": poi["name"],
                                     "area": row["payload"]["المنطقة"]})
    report["remainder_over_cap"] = max(0, len(candidates) - cap)
    # Yusuf 2026-12-27: mobile-carrying, bridge-convertible proposals are
    # auto-approved; conflicts/duplicates stay «جديد» (see auto_approve.py).
    import auto_approve
    auto, held = auto_approve.apply_auto_approval(proposals, directory)
    report["auto_approved"] = auto
    report["auto_approve_held"] = held
    status_by_no = {r["request_no"]: r["status"] for r in proposals}
    for entry in report["proposals"]:
        entry["status"] = status_by_no.get(entry["request_no"], NEW_STATUS)
    return report, proposals


# --- Supabase (same secret handling as publish_bridge.py) -------------------

def supabase_env():
    url = (os.environ.get("SUPABASE_URL") or "").rstrip("/")
    key = os.environ.get("SUPABASE_SERVICE_ROLE_KEY") or ""
    return url, key


def supabase_request(method, path, body=None):
    url, key = supabase_env()
    headers = {"apikey": key, "Content-Type": "application/json",
               "Prefer": "return=minimal"}
    # New-style sb_secret_ keys are not JWTs: sending them as Bearer makes
    # PostgREST reject writes with 403. Legacy service_role JWTs need it.
    if not key.startswith("sb_"):
        headers["Authorization"] = f"Bearer {key}"
    req = urllib.request.Request(
        url + path, method=method,
        data=json.dumps(body).encode("utf-8") if body is not None else None,
        headers=headers)
    with urllib.request.urlopen(req, timeout=30) as resp:
        raw = resp.read().decode("utf-8")
        return resp.status, json.loads(raw) if raw else None


def fetch_existing_requests():
    q = urllib.parse.urlencode({
        "select": "request_no,business_name,status,source,payload",
        "order": "created_at.asc",
        "limit": "5000",
    })
    _, rows = supabase_request("GET", f"/rest/v1/requests?{q}")
    return rows or []


def _is_unique_violation(ex):
    """PostgREST surfaces a Postgres unique violation as HTTP 409 with
    code 23505 in the body. Migration 006 makes a duplicate daily_osm
    element impossible in the database; that outcome means the activity
    was already proposed (race/retry), so skip it instead of failing."""
    body = ""
    if isinstance(ex, urllib.error.HTTPError):
        if ex.code == 409:
            return True
        try:
            body = ex.read().decode("utf-8", "replace")
        except Exception:
            body = ""
    return "23505" in (body + str(ex)) or "duplicate key" in (body + str(ex)).lower()


def insert_proposals(proposals):
    inserted, errors, skipped = [], [], []
    for row in proposals:
        try:
            supabase_request("POST", "/rest/v1/requests", row)
            inserted.append(row["request_no"])
        except Exception as ex:
            if _is_unique_violation(ex):
                skipped.append({"request_no": row["request_no"],
                                "element": (row.get("payload") or {}).get(OSM_ELEMENT_KEY),
                                "reason": "already_proposed"})
            else:
                errors.append({"request_no": row["request_no"], "error": str(ex)})
    return inserted, errors, skipped


def markdown_summary(report):
    lines = [
        "## التحديث اليومي من OpenStreetMap",
        "",
        f"- عناصر جُلبت (مسماة ومصنفة): {report['fetched']}",
        f"- داخل النطاق: {report['in_scope']}، خارج النطاق (>6 كم): {report['out_of_scope']}",
        f"- موجودة أصلاً في الدليل: {report['already_in_directory']}",
        f"- مقترحة من قبل (أي حالة): {report['already_proposed']}",
        f"- تكرارات مُنعت (لم تُدخل): {len(report.get('duplicates', []))} "
        f"(اسم: {sum(1 for d in report.get('duplicates', []) if d['reason'] == 'duplicate_name')}، "
        f"هاتف: {sum(1 for d in report.get('duplicates', []) if d['reason'] == 'duplicate_phone')}، "
        f"قرب+تشابه اسم: {sum(1 for d in report.get('duplicates', []) if d['reason'] == 'duplicate_nearby')})",
        f"- مرشحات جديدة: {report['new_candidates']}",
        f"- مقترحات هذا التشغيل: {len(report['proposals'])}"
        + (f" (تجريبي — لم تُدخل)" if report.get("dry_run") else f"، أُدخلت: {len(report.get('inserted', []))}"),
        f"- متبقٍ فوق الحد اليومي: {report['remainder_over_cap']}",
        f"- سجلات OSM قائمة تغيّرت (تقرير فقط): {len(report['changed'])}",
        f"- سجلات OSM لم تظهر في الاستخراج (تقرير فقط): {len(report['missing_from_extract'])}",
    ]
    if report.get("note"):
        lines += ["", report["note"]]
    if report["proposals"]:
        lines += ["", "### المقترحات", ""]
        lines += [f"- {p['name']} ({p['element']}) — {p['area']} — {p['request_no']}"
                  for p in report["proposals"]]
    import auto_approve
    lines += auto_approve.report_section(report.get("auto_approved", []),
                                          report.get("auto_approve_held", []))
    if report["changed"]:
        lines += ["", "### تغيّرات في سجلات قائمة (لا تعديل تلقائي)", ""]
        lines += [f"- {c['id']} {c['name_ar']}: {json.dumps(c['changes'], ensure_ascii=False)}"
                  for c in report["changed"][:50]]
    return "\n".join(lines) + "\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dry-run", action="store_true",
                    help="fetch + compare + report, insert nothing")
    ap.add_argument("--input", help="Overpass JSON file instead of fetching (offline/testing)")
    ap.add_argument("--existing-requests",
                    help="JSON file of existing requests instead of fetching from Supabase")
    ap.add_argument("--max-proposals", type=int, default=DEFAULT_CAP)
    ap.add_argument("--report", help="write JSON report to this path")
    ap.add_argument("--summary", help="write Markdown summary to this path")
    args = ap.parse_args()
    today = datetime.date.today().isoformat()
    url, key = supabase_env()
    have_secrets = bool(url and key)

    if not args.dry_run and not have_secrets and not args.input:
        print("SUPABASE_URL / SUPABASE_SERVICE_ROLE_KEY غير مضبوطة — لا تغيير")
        return 0

    anchor_list = anchors()
    if args.input:
        with open(args.input, encoding="utf-8") as f:
            data = json.load(f)
    else:
        try:
            data = fetch_overpass(bbox(anchor_list))
        except RuntimeError as ex:
            print(f"فشل جلب OpenStreetMap: {ex} — لم يُدخل شيء", file=sys.stderr)
            return 1
    pois, skipped = parse_overpass(data)

    records = load_json("data/businesses/records.json", {"records": []})["records"]
    contributions = load_json("data/businesses/contributions.json", {"records": []})["records"]
    # Admin-deactivated/deleted businesses are absent from records.json but
    # still exist: their pre-override snapshots count as existing, so the
    # daily update never re-proposes an activity Yusuf switched off.
    ov_state = load_json("data/businesses/overrides-applied.json", {}) or {}
    known_ids = {r.get("id") for r in records} | {r.get("id") for r in contributions}
    for bid, original in (ov_state.get("originals") or {}).items():
        if original and bid not in known_ids:
            records.append(original)

    note = None
    if args.existing_requests:
        with open(args.existing_requests, encoding="utf-8") as f:
            existing_requests = json.load(f)
    elif have_secrets:
        existing_requests = fetch_existing_requests()
    else:
        existing_requests = []
        note = ("ملاحظة: أسرار Supabase غير مضبوطة، فتخطّينا فحص الطلبات القائمة؛ "
                "أعداد «مقترحة من قبل» قد تكون أقل من الحقيقة في هذا التشغيل التجريبي.")

    report, proposals = classify(pois, records, contributions, existing_requests,
                                 anchor_list, args.max_proposals, today)
    report["skipped_unmapped_or_unnamed"] = skipped
    report["dry_run"] = bool(args.dry_run)
    report["date"] = today
    if note:
        report["note"] = note

    exit_code = 0
    if args.dry_run:
        report["inserted"] = []
    elif not have_secrets:
        report["inserted"] = []
        report["note"] = "أسرار Supabase غير مضبوطة — لم تُدخل مقترحات"
    else:
        inserted, errors, skipped = insert_proposals(proposals)
        report["inserted"] = inserted
        report["insert_errors"] = errors
        report["insert_skipped_already_proposed"] = skipped
        if errors:
            exit_code = 1

    print(markdown_summary(report))
    if args.report:
        with open(args.report, "w", encoding="utf-8") as f:
            json.dump(report, f, ensure_ascii=False, indent=2)
    if args.summary:
        with open(args.summary, "w", encoding="utf-8") as f:
            f.write(markdown_summary(report))
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
