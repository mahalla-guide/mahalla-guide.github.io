# -*- coding: utf-8 -*-
"""Publish bridge: approved Supabase requests -> contributions layer -> records.json.

Why a separate layer: scripts/build_businesses.py rewrites records.json from the
OSM extract, so approved community submissions merged straight into records.json
would vanish on the next full rebuild. Approved submissions therefore live in
data/businesses/contributions.json (keyed by request_no, ids in the reserved
b90001+ range) and are merged into records.json by this script before the page
builders run. Re-running is idempotent: request_no is the identity.

Modes:
  sync          fetch status='معتمد للنشر' from Supabase (or --input FILE for
                offline/testing), convert, update contributions.json, merge
                into records.json, write a JSON report.
  merge         merge contributions.json into records.json only.
  verify-live   check each contribution is live: business page, category page,
                search index, sitemap. Exit non-zero if any check fails.
  mark          after verify-live succeeds, set Supabase status='تم النشر'
                (+ published_* columns when the migration has been applied).

Admin overrides (edit/delete/activate/deactivate, migration 007):
  sync also fetches public.business_overrides and applies them after the
  contributions merge, so an admin edit/delete survives OSM rebuilds.
  The pre-override record is snapshotted in
  data/businesses/overrides-applied.json; each run first reverts the
  previously applied overrides from those snapshots, then applies the
  current set — so removing an override row restores the original
  business exactly. Edited records keep their original sources and
  verification_status (an admin edit is not source verification); an
  «تعديل إداري» source entry with the date is appended. An edit override
  with fields.active=false deactivates the business: it is removed from
  all public outputs exactly like delete, but the decision (and any edit
  fields saved with it) stays in the override row, so reactivating
  (active=true) or removing the row brings it back. No schema change:
  active lives in the fields jsonb.

Secrets come from the environment only (SUPABASE_URL,
SUPABASE_SERVICE_ROLE_KEY) and are expected in GitHub Actions repo secrets.
Without them, sync/mark exit 0 with a clear notice and change nothing, so a
scheduled run never fails noisily before the secrets are configured.

Admin villages (migration 010): sync also fetches public.admin_villages
(owner/editor-added قرية/عزبة, ids v1001+) and merges active rows into
data/geography/villages.json (source_admin) before builds, so the village
page/counts/sitemap and area validation include them. Deactivating a
village that still has businesses is blocked and reported, never orphaning
records. Last known set is kept in data/geography/admin-villages-applied.json.

Privacy: submitter name/contact and reviewer notes are never copied. The
business phone is published only with explicit consent in the payload.
Conflicts (address vs chosen area, specialty vs sector, local-unit/other area,
possible duplicate) hold that one request with a reason in the report; they
never silently reclassify and never block the rest of the batch.
"""
import argparse, copy, datetime, html, json, math, os, re, sys, unicodedata, urllib.parse, urllib.request

ROOT = os.environ.get("SITE_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BASE_URL = "https://www.daleelelmahalla.com"
APPROVED = "معتمد للنشر"
PUBLISHED = "تم النشر"
RESERVED_ID_START = 90001

# Payload keys are the Arabic form labels (assets/js/form.js sends label->value);
# English field names are accepted too for future importers (e.g. Excel).
KEYS = {
    "name": ["اسم النشاط", "business_name", "name_ar", "name"],
    # category_label last: it carries the Arabic label (mapped to its slug
    # in convert), but a drifted import RPC may have stored the slug there;
    # either value resolves, while القطاع/category_slug stay authoritative.
    "category": ["القطاع", "category_slug", "category", "category_label"],
    "specialty": ["التخصص (اختياري)", "التخصص", "specialty", "subcategory"],
    "location": ["المنطقة", "area_id", "village_id", "location", "area"],
    "address": ["العنوان بالتفصيل", "العنوان", "address", "address_text"],
    "description": ["وصف مختصر للنشاط", "وصف مختصر", "الوصف", "description",
                    "description_ar", "desc"],
    "phone": ["رقم هاتف النشاط", "رقم هاتف النشاط (اختياري)", "رقم الهاتف", "الهاتف",
              "phone_number", "business_phone", "contact_phone", "telephone",
              "mobile", "tel", "phone"],
    "website": ["الموقع الإلكتروني", "website_url", "website"],
    "facebook": ["الموقع أو صفحة فيسبوك (اختياري)", "الموقع أو صفحة فيسبوك",
                 "الموقع أو فيسبوك", "facebook_url", "facebook"],
    "working_hours": ["مواعيد العمل", "working_hours", "hours"],
    "data_source": ["مصدر البيانات", "data_source", "source"],
    "consent_phone": ["موافقة نشر رقم الهاتف", "موافقة نشر الهاتف",
                      "أوافق على نشر رقم هاتف النشاط في الدليل بعد المراجعة (اختياري)",
                      "consent_publish_phone", "publish_phone", "phone_consent",
                      "publish_phone_consent", "consent_to_publish_phone",
                      "show_phone", "phone_visible", "display_phone",
                      "نشر الهاتف", "consent"],
}


def norm(s):
    s = unicodedata.normalize("NFKD", str(s or ""))
    s = "".join(c for c in s if not unicodedata.combining(c))
    for a, b in [("أ", "ا"), ("إ", "ا"), ("آ", "ا"), ("ى", "ي"), ("ة", "ه"), ("ؤ", "و"), ("ئ", "ي")]:
        s = s.replace(a, b)
    return re.sub(r"[\s\-_،,./()]+", "", s.lower())


def digits(s):
    return re.sub(r"\D", "", str(s or ""))


def phone_key(s):
    """Same normalization as daily_source_update.phone_key: +20/0020/0
    writings of one Egyptian number must compare equal, otherwise a
    daily_osm proposal could slip past the duplicate guard on format."""
    d = digits(s)
    if d.startswith("0020"):
        d = d[4:]
    elif d.startswith("20") and len(d) > 10:
        d = d[2:]
    return d.lstrip("0")


_GENERIC_RAW = ("مسجد المسجد صيدلية مطعم كافيه مقهى محل سوبر ماركت مدرسة مستشفى "
                "عيادة محطة بنزين وقود ورشة مكتب شركة مركز سنتر عزبة قرية الكبير "
                "الكبرى الجديدة الجديد الأهلي العام").split()
GENERIC_TOKENS = {norm(w) for w in _GENERIC_RAW}


def similar_name(a, b):
    """Mirror of daily_source_update.similar_name (nearby-duplicate rule)."""
    na, nb = norm(a), norm(b)
    if not na or not nb:
        return False
    if na == nb:
        return True
    if min(len(na), len(nb)) >= 6 and (na in nb or nb in na):
        return True
    ta = {norm(w) for w in re.split(r"[\s\-_،,./()]+", str(a or "")) if norm(w)}
    tb = {norm(w) for w in re.split(r"[\s\-_،,./()]+", str(b or "")) if norm(w)}
    if not ta or not tb:
        return False
    shared = ta & tb
    if not (shared - GENERIC_TOKENS):
        return False
    return len(shared) / len(ta | tb) >= 0.6


def parse_coords(value):
    try:
        if isinstance(value, dict):
            return float(value["lat"]), float(value["lon"])
        parts = str(value or "").replace(";", ",").split(",")
        if len(parts) == 2:
            return float(parts[0]), float(parts[1])
    except (TypeError, ValueError, KeyError):
        pass
    return None


def haversine_m(a, b, c, d):
    R = 6371000.0
    p1, p2 = math.radians(a), math.radians(c)
    dp, dl = math.radians(c - a), math.radians(d - b)
    x = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * R * math.asin(math.sqrt(x))


def load_json(rel, default=None):
    p = os.path.join(ROOT, rel)
    if not os.path.exists(p):
        return default
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def save_json(rel, data):
    p = os.path.join(ROOT, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")


def pick(payload, field):
    for k in KEYS[field]:
        v = payload.get(k)
        if v is not None and str(v).strip() != "":
            return str(v).strip()
    return ""


def date_part(v, fallback):
    m = re.match(r"(\d{4}-\d{2}-\d{2})", str(v or ""))
    return m.group(1) if m else fallback


class Context:
    def __init__(self):
        cats = load_json("data/categories/categories.json", {"records": []})["records"]
        self.sectors = {c["slug"]: c for c in cats}
        self.sub_sector = {}
        self.sub_names = {}
        for c in cats:
            for x in c.get("subcategories", []):
                self.sub_sector[x["slug"]] = c["slug"]
                self.sub_names[x["slug"]] = x["name_ar"]
        self.villages = {v["id"]: v for v in load_json("data/geography/villages.json", {"records": []})["records"]}
        self.units = {u["id"]: u for u in load_json("data/geography/local-units.json", {"records": []})["records"]}
        self.unit_id_by_name = {norm(u["name_ar"]): u["id"] for u in self.units.values()}
        self.place_names = [(norm(v["name_ar"]), v["name_ar"]) for v in self.villages.values()]
        self.place_names += [(norm(u["name_ar"]), u["name_ar"]) for u in self.units.values()]



def match_specialty(ctx, specialty):
    """Best subcategory for a free-text specialty, or None.

    Exact name match beats substring containment, and a longer overlap
    beats a shorter one. Without this, «خدمات الكمبيوتر» (professional
    services) matched «الكمبيوتر» (trade) first by dict order and was
    held as a specialty/sector conflict, and «الملابس الجاهزة»
    (industry) matched the longer textiles label containing it.
    """
    ns = norm(specialty)
    best = None
    for slug, sub_name in ctx.sub_names.items():
        nn = norm(sub_name)
        if len(nn) < 4:
            continue
        if nn == ns:
            score = (2, len(nn))
        elif nn in ns or ns in nn:
            score = (1, min(len(nn), len(ns)))
        else:
            continue
        if best is None or score > best[0]:
            best = (score, slug)
    return best[1] if best else None

# The live import_requests RPC drops every consent key from the stored
# payload (2027-01-01 dalilimex batch: phones hidden despite consent
# «نعم» in the reviewed file), while desc survives. Excel import
# therefore also carries consent as a trailing marker in the
# description; the bridge reads it and strips it before publishing.
# A blanket excel_import=>show rule would leak «لا» rows, whose
# consent is dropped exactly the same way, so the marker must say yes.
CONSENT_MARKER_RE = re.compile(r"\s*\[phone-consent:(yes|no)\]\s*$")


def phone_consent(payload, description=""):
    """Explicit consent only, fail-closed: any negative answer under any
    label variant vetoes publishing, even if another variant says yes.
    Submitter contact fields are never consulted here."""
    values = [str(payload[k]).strip() for k in KEYS["consent_phone"]
              if payload.get(k) is not None and str(payload[k]).strip() != ""]
    vals = [v.lower() for v in values]
    negatives = ("لا", "no", "false", "0", "غير موافق")
    if any(v in negatives or v.startswith("لا") for v in vals):
        return False
    if any(v in ("نعم", "true", "1", "yes", "موافق") for v in vals):
        return True
    m = CONSENT_MARKER_RE.search(str(description or ""))
    return bool(m and m.group(1) == "yes")


def convert(req, ctx, existing, taken_ids):
    """Return (record, None) or (None, hold_reason)."""
    payload = req.get("payload") or {}
    request_no = req.get("request_no") or pick(payload, "name")
    name = pick(payload, "name") or str(req.get("business_name") or "").strip()
    category = pick(payload, "category")
    # Exact Arabic sector label -> slug (import drift safety net; no reclassify).
    category = {c["name_ar"]: slug for slug, c in ctx.sectors.items()}.get(category, category)
    specialty = pick(payload, "specialty")
    if specialty == "أخرى":
        specialty = str(payload.get("اكتب التخصص") or "").strip()
    location = pick(payload, "location")
    address = pick(payload, "address")
    description = pick(payload, "description")
    phone = pick(payload, "phone")
    consent = phone_consent(payload, description)
    description = CONSENT_MARKER_RE.sub("", description).strip()
    website = pick(payload, "website")
    facebook = pick(payload, "facebook")

    if not name:
        return None, "اسم النشاط مفقود"
    if category not in ctx.sectors:
        return None, f"قطاع غير معروف: {category or '(فارغ)'}"

    # Specialty that clearly belongs to another sector: hold, never reclassify.
    subcategory = None
    if specialty:
        slug = match_specialty(ctx, specialty)
        if slug:
            if ctx.sub_sector[slug] != category:
                return None, (f"تعارض تخصص/قطاع: التخصص «{specialty}» يطابق تصنيفاً فرعياً "
                              f"في قطاع آخر ({ctx.sub_sector[slug]}) بينما القطاع المختار {category}")
            subcategory = slug

    loc = {"area_type": None, "city": "المحلة الكبرى", "village_id": None,
           "hamlet_id": None, "district_id": None, "local_unit_id": None,
           "neighborhood": None, "street": None, "address_text": address or None,
           "coordinates": None, "google_maps_url": None}
    if location in ("مدينة المحلة الكبرى", "المحلة الكبرى", "المدينة"):
        location = "city-mahalla"
    if location == "city-mahalla":
        loc["area_type"] = "city"
        na = norm(address)
        for np_, place in ctx.place_names:
            if len(np_) >= 4 and np_ in na and place != "المحلة الكبرى":
                return None, (f"تعارض عنوان/منطقة: المنطقة المختارة مدينة المحلة الكبرى "
                              f"لكن العنوان يذكر «{place}»")
    elif re.fullmatch(r"v\d{3}", location or ""):
        if location not in ctx.villages:
            return None, f"قرية غير معروفة: {location}"
        loc["area_type"] = "village"
        loc["village_id"] = location
        loc["local_unit_id"] = ctx.unit_id_by_name.get(norm(ctx.villages[location].get("local_unit") or ""))
    elif re.fullmatch(r"u\d{3}", location or ""):
        return None, "المنطقة وحدة محلية بلا قرية محددة — تحتاج إسناداً موثقاً لقرية قبل النشر"
    elif location == "other":
        return None, "المنطقة «مكان آخر» — تحتاج مراجعة يدوية قبل النشر"
    else:
        return None, f"منطقة غير معروفة: {location or '(فارغة)'}"

    # Duplicate guard against the published directory and other contributions.
    # Phone comparison is format-insensitive (+20/0020/0), and a proposal
    # carrying coordinates (daily_osm «إحداثيات») is also held when a
    # similarly-named record sits within 150 m — proximity alone never
    # blocks, so distinct nearby activities (e.g. two mosques) still pass.
    nname, nphone = norm(name), phone_key(phone)
    coords = parse_coords(payload.get("إحداثيات"))
    for r in existing:
        if r.get("contribution_id") == request_no:
            continue
        if norm(r.get("name_ar")) == nname:
            return None, f"تكرار محتمل: اسم مطابق لسجل قائم {r.get('id')}"
        rphone = phone_key((r.get("contact") or {}).get("phone"))
        if nphone and rphone and nphone == rphone:
            return None, f"تكرار محتمل: رقم هاتف مطابق لسجل قائم {r.get('id')}"
        if coords:
            rc = parse_coords((r.get("location") or {}).get("coordinates"))
            if rc and haversine_m(coords[0], coords[1], rc[0], rc[1]) <= 150 \
                    and similar_name(name, r.get("name_ar")):
                return None, (f"تكرار محتمل: اسم مشابه لسجل قائم {r.get('id')} "
                              "على بعد أقل من 150 متراً")

    contact = {"phone": phone if (phone and consent) else None,
               "whatsapp": None, "website": None, "facebook": None}
    # Website and Facebook are separate fields; a facebook.com URL that
    # landed in the website field (old combined column) still routes to
    # contact.facebook, never the other way round.
    for url in (website, facebook):
        if not url or not re.match(r"https?://", url):
            continue
        if "facebook.com" in url:
            contact["facebook"] = contact["facebook"] or url
        else:
            contact["website"] = contact["website"] or url

    today = datetime.date.today().isoformat()
    biz_id = taken_ids.get(request_no)
    if not biz_id:
        used = {int(r["id"][1:]) for r in existing if re.fullmatch(r"b\d{5}", r.get("id") or "")}
        used |= {int(v[1:]) for v in taken_ids.values()}
        n = RESERVED_ID_START
        while n in used:
            n += 1
        biz_id = f"b{n:05d}"
        taken_ids[request_no] = biz_id

    record = {
        "id": biz_id,
        "slug": biz_id,
        "name_ar": name,
        "name_en": None,
        "name_popular": None,
        "description": description or None,
        "category_slug": category,
        "subcategory_slug": subcategory,
        "specialty": specialty or None,
        "location": loc,
        "contact": contact,
        "working_hours": pick(payload, "working_hours") or None,
        "services": [],
        "verification_status": "PUBLISHED",
        "sources": [{
            # Excel-imported rows declare their own source (mandatory in the
            # template/RPC); never mislabel them as owner form submissions.
            "name": (f"استيراد إكسل من لوحة التحكم — المصدر المعلن: {pick(payload, 'data_source')} — طلب {request_no}"
                     if req.get("source") == "excel_import" and pick(payload, "data_source")
                     else f"مساهمة صاحب النشاط عبر نموذج الدليل — طلب {request_no}"),
            "url": f"{BASE_URL}/add/",
            "license": None,
            "source_last_modified": date_part(req.get("reviewed_at"), today),
        }],
        "contribution_id": request_no,
        "phone_consent": consent,
        "data_extracted_at": date_part(req.get("created_at"), today),
        "last_reviewed": date_part(req.get("reviewed_at"), today),
        "notes": "منشور بمصدر معلن (مساهمة صاحب النشاط بعد مراجعة واعتماد) — غير مؤكد رسمياً.",
    }
    return record, None


def contributions_path():
    return "data/businesses/contributions.json"


def load_contributions():
    d = load_json(contributions_path(), None)
    if not d:
        return {"metadata": {"title": "مساهمات معتمدة منشورة", "id_range": "b90001+",
                             "note": "طبقة مستقلة لا تمحوها إعادة بناء OSM؛ المفتاح request_no في contribution_id"},
                "records": []}
    d.setdefault("records", [])
    return d


def merge_contributions_into(data, contributions):
    records = data.get("records", [])
    contrib_ids = {r["contribution_id"] for r in contributions["records"]}
    kept = [r for r in records
            if r.get("contribution_id") not in contrib_ids
            and not (re.fullmatch(r"b9\d{4}", r.get("id") or "") and r.get("contribution_id"))]
    data["records"] = kept + sorted(contributions["records"], key=lambda r: r["id"])
    return data


def save_records(data):
    if isinstance(data.get("metadata"), dict) and "record_count" in data["metadata"]:
        data["metadata"]["record_count"] = len(data["records"])
    save_json("data/businesses/records.json", data)
    return len(data["records"])


def merge_into_records(contributions):
    data = load_json("data/businesses/records.json", {"metadata": {}, "records": []})
    return save_records(merge_contributions_into(data, contributions))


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


def fetch_approved():
    q = urllib.parse.urlencode({
        "status": f"eq.{APPROVED}",
        "select": "id,request_no,business_name,status,source,payload,created_at,reviewed_at",
        "order": "reviewed_at.asc",
    })
    _, rows = supabase_request("GET", f"/rest/v1/requests?{q}")
    return rows or []


# --- admin overrides (edit/delete published businesses) -------------------

OVERRIDE_FIELDS = {"name_ar", "category_slug", "subcategory_slug", "specialty",
                   "description", "working_hours", "contact", "location", "active",
                   "phone_consent", "image_url"}
# Activity images are admin-only uploads (migration 024): the override may
# only point at this project's public business-images bucket, never at an
# arbitrary external URL a visitor could have supplied.
BUSINESS_IMAGE_RE = re.compile(
    r"^https://icpqzsemkqnelijqzllh\.supabase\.co/storage/v1/object/public/"
    r"business-images/[A-Za-z0-9._~%/-]+$")
OVERRIDE_CONTACT = {"phone", "website", "facebook"}
OVERRIDE_LOCATION = {"area_type", "village_id", "address_text", "coordinates", "google_maps_url"}


def overrides_state_path():
    return "data/businesses/overrides-applied.json"


def load_overrides_state():
    d = load_json(overrides_state_path(), None)
    if not d:
        return {"overrides": [], "originals": {}}
    d.setdefault("overrides", [])
    d.setdefault("originals", {})
    return d


def fetch_overrides():
    q = urllib.parse.urlencode({
        "select": "business_id,action,fields,note,updated_by,updated_at",
        "order": "business_id.asc",
    })
    _, rows = supabase_request("GET", f"/rest/v1/business_overrides?{q}")
    return rows or []


def validate_override_fields(fields, ctx, record):
    """Return error string or None. Whitelist only; never trust the row."""
    if not isinstance(fields, dict):
        return "fields ليست كائناً"
    unknown = set(fields) - OVERRIDE_FIELDS
    if unknown:
        return f"حقول غير مسموحة: {', '.join(sorted(unknown))}"
    if "name_ar" in fields and not str(fields["name_ar"] or "").strip():
        return "اسم النشاط فارغ"
    if "active" in fields and not isinstance(fields["active"], bool):
        return "حالة النشاط (active) يجب أن تكون true أو false"
    if "phone_consent" in fields and not isinstance(fields["phone_consent"], bool):
        return "إظهار الهاتف (phone_consent) يجب أن يكون true أو false"
    if "image_url" in fields and fields["image_url"] is not None and \
            not BUSINESS_IMAGE_RE.match(str(fields["image_url"])):
        return "رابط صورة النشاط غير صالح"
    category = fields.get("category_slug", record.get("category_slug"))
    if category not in ctx.sectors:
        return f"قطاع غير معروف: {category or '(فارغ)'}"
    sub = fields.get("subcategory_slug")
    if sub:
        if sub not in ctx.sub_sector:
            return f"تصنيف فرعي غير معروف: {sub}"
        if ctx.sub_sector[sub] != category:
            return "التصنيف الفرعي لا يتبع القطاع المختار"
    contact = fields.get("contact") or {}
    if not isinstance(contact, dict) or set(contact) - OVERRIDE_CONTACT:
        return "حقول تواصل غير مسموحة"
    for k in ("website", "facebook"):
        v = contact.get(k)
        if v and not re.match(r"https?://", str(v)):
            return f"رابط غير صالح: {k}"
    loc = fields.get("location") or {}
    if not isinstance(loc, dict) or set(loc) - OVERRIDE_LOCATION:
        return "حقول موقع غير مسموحة"
    if loc:
        area = loc.get("area_type")
        if area not in ("city", "village"):
            return f"نوع منطقة غير معروف: {area or '(فارغ)'}"
        if area == "village" and loc.get("village_id") not in ctx.villages:
            return f"قرية غير معروفة: {loc.get('village_id') or '(فارغة)'}"
        coords = loc.get("coordinates")
        if coords is not None:
            if not isinstance(coords, dict) or not isinstance(coords.get("lat"), (int, float)) \
                    or not isinstance(coords.get("lon"), (int, float)) \
                    or not (-90 <= coords["lat"] <= 90 and -180 <= coords["lon"] <= 180):
                return "إحداثيات غير صالحة"
        gmaps = loc.get("google_maps_url")
        if gmaps and not re.match(r"https?://", str(gmaps)):
            return "رابط خرائط غير صالح"
    return None


def district_from_address(loc):
    """قسم/حي named in the address wins: قسم 2/ثانٍ -> n002, قسم 1/أول -> n001."""
    addr = norm(" ".join(str((loc or {}).get(k) or "")
                         for k in ("street", "address_text", "neighborhood")))
    second = any(s in addr for s in ("قسم2", "قسم٢", "قسمثان", "حيثان"))
    first = any(s in addr for s in ("قسم1", "قسم١", "قسماول", "حياول"))
    if second and first:
        return None  # conflicting signals: hold, never guess
    if second:
        return "n002"
    if first:
        return "n001"
    return None


def normalize_city_district(records):
    """Yusuf's rule (2027-01-02): a record carrying BOTH a village_id (from
    nearest-village assignment) and a district_id (source locality قسم 1/2)
    is a city record — the district wins over the nearest village. District
    comes from the address قسم when present, else the source district.
    Returns how many records were flipped."""
    flipped = 0
    for record in records:
        loc = record.get("location") or {}
        if loc.get("village_id") and loc.get("district_id") in ("n001", "n002"):
            loc["district_id"] = district_from_address(loc) or loc["district_id"]
            loc["area_type"] = "city"
            loc["village_id"] = None
            loc["hamlet_id"] = None
            loc["local_unit_id"] = None
            record["location"] = loc
            flipped += 1
        elif (loc.get("area_type") == "city" and not loc.get("village_id")
              and loc.get("district_id") not in ("n001", "n002")):
            # City record with no district: derive only from an explicit,
            # non-conflicting قسم/حي named in its own address.
            derived = district_from_address(loc)
            if derived:
                loc["district_id"] = derived
                record["location"] = loc
                flipped += 1
    return flipped


def derive_subcategories(records, ctx):
    """Fill a missing subcategory from the record's own specialty text
    when it matches a subcategory of the same sector. No guessing:
    match_specialty requires a name overlap and the sector must agree."""
    filled = 0
    for record in records:
        if not record.get("subcategory_slug") and record.get("specialty"):
            slug = match_specialty(ctx, record["specialty"])
            if slug and ctx.sub_sector.get(slug) == record.get("category_slug"):
                record["subcategory_slug"] = slug
                filled += 1
    return filled


def apply_edit(record, fields, ctx, override):
    for k in ("name_ar", "category_slug", "specialty", "description", "working_hours", "image_url"):
        if k in fields:
            v = fields[k]
            record[k] = str(v).strip() if isinstance(v, str) and v.strip() else (v or None)
    if "subcategory_slug" in fields:
        record["subcategory_slug"] = fields["subcategory_slug"] or None
    elif record.get("subcategory_slug") and \
            ctx.sub_sector.get(record["subcategory_slug"]) != record.get("category_slug"):
        record["subcategory_slug"] = None  # sector changed: old sub no longer fits
    if not record.get("subcategory_slug") and record.get("specialty"):
        slug = match_specialty(ctx, record["specialty"])
        if slug and ctx.sub_sector[slug] == record.get("category_slug"):
            record["subcategory_slug"] = slug
    contact = fields.get("contact") or {}
    if contact:
        record.setdefault("contact", {})
        for k, v in contact.items():
            record["contact"][k] = str(v).strip() if isinstance(v, str) and v.strip() else None
    loc = fields.get("location") or {}
    if loc:
        record.setdefault("location", {})
        record["location"]["area_type"] = loc["area_type"]
        if loc["area_type"] == "village":
            vid = loc["village_id"]
            record["location"]["village_id"] = vid
            record["location"]["district_id"] = None
            record["location"]["local_unit_id"] = ctx.unit_id_by_name.get(
                norm(ctx.villages[vid].get("local_unit") or ""))
        else:
            record["location"]["village_id"] = None
            record["location"]["local_unit_id"] = None
            # District is not an override field; derive it from the address
            # (قسم 2 / حي ثانٍ -> n002, قسم 1 / حي أول -> n001) so a city
            # record never keeps a stale district from its village days.
            derived = district_from_address(record["location"])
            if derived:
                record["location"]["district_id"] = derived
        if "address_text" in loc:
            v = loc["address_text"]
            record["location"]["address_text"] = str(v).strip() if isinstance(v, str) and v.strip() else None
        if loc.get("coordinates"):
            record["location"]["coordinates"] = loc["coordinates"]
        if loc.get("google_maps_url"):
            record["location"]["google_maps_url"] = loc["google_maps_url"]
    today = date_part(override.get("updated_at"), datetime.date.today().isoformat())
    record["last_reviewed"] = today
    record["admin_override"] = {"action": "edit", "updated_at": today}
    sources = record.setdefault("sources", [])
    marker = {"name": "تعديل إداري من لوحة تحكم الدليل", "url": f"{BASE_URL}/admin/",
              "license": None, "source_last_modified": today}
    if not any(s.get("name") == marker["name"] and s.get("source_last_modified") == today
               for s in sources if isinstance(s, dict)):
        sources.append(marker)
    return record


def apply_overrides(records, overrides, ctx, state):
    """Revert previously applied overrides from snapshots, then apply the
    current set. Returns (records, applied_report, new_state). Idempotent:
    running twice with the same overrides yields identical records."""
    by_id = {r["id"]: r for r in records}
    for bid, original in (state.get("originals") or {}).items():
        by_id.pop(bid, None)
        if original:
            by_id[bid] = copy.deepcopy(original)
    applied, originals = [], {}
    for ov in sorted(overrides or [], key=lambda o: o.get("business_id") or ""):
        bid, action = ov.get("business_id"), ov.get("action")
        record = by_id.get(bid)
        if action not in ("edit", "delete") or not bid:
            applied.append({"business_id": bid, "action": action, "status": "rejected",
                            "reason": "إجراء غير معروف"})
            continue
        if record is None:
            applied.append({"business_id": bid, "action": action, "status": "skipped",
                            "reason": "النشاط غير موجود في البيانات"})
            continue
        originals[bid] = copy.deepcopy(record)
        if action == "delete":
            del by_id[bid]
            applied.append({"business_id": bid, "action": "delete", "status": "applied",
                            "name_ar": record.get("name_ar")})
            continue
        fields = ov.get("fields") or {}
        error = validate_override_fields(fields, ctx, record)
        if error:
            applied.append({"business_id": bid, "action": "edit", "status": "rejected",
                            "reason": error, "name_ar": record.get("name_ar")})
            continue
        if fields.get("active") is False:
            # Deactivated: removed from public outputs like delete, but the
            # override row (with any edit fields) and the snapshot remain,
            # so reactivation/restore brings it back exactly.
            del by_id[bid]
            applied.append({"business_id": bid, "action": "edit", "status": "applied",
                            "active": False,
                            "name_ar": fields.get("name_ar") or record.get("name_ar"),
                            "category_slug": fields.get("category_slug")
                            or record.get("category_slug")})
            continue
        edited = apply_edit(copy.deepcopy(record), fields, ctx, ov)
        # An override that merely carries the record's existing village
        # (the edit form saving the displayed area) must not undo the
        # city-district rule: restore the district so normalization below
        # flips it back to city. Moving to a DIFFERENT village is an
        # explicit admin choice and is respected as-is.
        orig_loc = record.get("location") or {}
        ov_loc = fields.get("location") or {}
        if (orig_loc.get("village_id") and orig_loc.get("district_id")
                and ov_loc.get("area_type") == "village"
                and ov_loc.get("village_id") == orig_loc.get("village_id")):
            edited["location"]["district_id"] = (
                district_from_address(edited["location"])
                or orig_loc["district_id"])
        # Phone visibility is tied to an explicit decision, never silent:
        # - override phone_consent True (admin switched «إظهار رقم الهاتف
        #   للزوار» ON in the edit form) publishes the override phone,
        #   even when the original submission said «لا» — the toggle is
        #   the explicit admin consent, recorded on the record.
        # - override phone_consent False hides phone (and WhatsApp).
        # - legacy overrides without the toggle keep the old rule:
        #   submitter consent «لا» still vetoes the phone, while records
        #   whose phone was already public (consent True or a public
        #   source record) keep showing it.
        if fields.get("phone_consent") is True:
            edited["phone_consent"] = True
        elif fields.get("phone_consent") is False or \
                edited.get("phone_consent") is False:
            edited["phone_consent"] = False
            edited.setdefault("contact", {})["phone"] = None
            edited["contact"]["whatsapp"] = None
        by_id[bid] = edited
        applied.append({"business_id": bid, "action": "edit", "status": "applied",
                        "active": True,
                        "name_ar": edited.get("name_ar"),
                        "category_slug": edited.get("category_slug")})
    # Preserve directory order: original order first, restored/new at end by id.
    order = {r["id"]: i for i, r in enumerate(records)}
    out = sorted(by_id.values(), key=lambda r: (order.get(r["id"], len(order)), r["id"]))
    normalize_city_district(out)
    derive_subcategories(out, ctx)
    new_state = {"overrides": overrides or [], "originals": originals}
    return out, applied, new_state


# --- admin villages (add village/hamlet, migration 010) -------------------

def villages_state_path():
    return "data/geography/admin-villages-applied.json"


def load_villages_state():
    d = load_json(villages_state_path(), None)
    return d if isinstance(d, dict) and isinstance(d.get("villages"), list) else {"villages": []}


def fetch_admin_villages():
    q = urllib.parse.urlencode({
        "select": "id,name_ar,type,local_unit_id,local_unit_name,parent_village_id,lat,lon,is_active,created_by,updated_at",
        "order": "id.asc",
    })
    _, rows = supabase_request("GET", f"/rest/v1/admin_villages?{q}")
    return rows or []


def admin_village_record(row):
    coords = None
    if row.get("lat") is not None and row.get("lon") is not None:
        coords = {"lat": row["lat"], "lon": row["lon"],
                  "source": "إضافة إدارية من لوحة تحكم الدليل",
                  "precision": "مدخلة إدارياً — تحتاج تأكيداً ميدانياً"}
    return {
        "id": row["id"], "name_ar": row["name_ar"], "name_en": None,
        "type": "hamlet_izba" if row.get("type") == "hamlet" else "village",
        "local_unit": row.get("local_unit_name"),
        "parent_village": row.get("parent_village_id"),
        "markaz": "المحلة الكبرى", "governorate": "الغربية",
        "coordinates": coords,
        "sources": ["https://www.daleelelmahalla.com/admin/#/locations"],
        "source_documents": [],
        "verification_status": "reported_secondary",
        "last_reviewed": date_part(row.get("updated_at"), None),
        "notes": "أُضيفت من لوحة الإدارة" + (f" بواسطة {row['created_by']}" if row.get("created_by") else ""),
        "source_admin": True,
    }


def merge_admin_villages(villages_data, rows, records):
    """Merge admin villages into villages.json data. Returns
    (villages_data, report_list). Idempotent: previously merged admin
    records are dropped and rebuilt from the current row set. An inactive
    village that still has businesses is kept and reported blocked."""
    used = {}
    for r in records or []:
        vid = (r.get("location") or {}).get("village_id")
        if vid:
            used[vid] = used.get(vid, 0) + 1
    kept = [v for v in villages_data.get("records", []) if not v.get("source_admin")]
    static_ids = {v["id"] for v in kept}
    report = []
    for row in sorted(rows or [], key=lambda x: x.get("id") or ""):
        vid = row.get("id")
        if not vid or vid in static_ids or not str(row.get("name_ar") or "").strip():
            report.append({"id": vid, "status": "rejected",
                           "reason": "معرف متعارض مع قرية ثابتة أو اسم فارغ"})
            continue
        if row.get("is_active") is False:
            if used.get(vid):
                kept.append(admin_village_record(row))
                report.append({"id": vid, "name_ar": row["name_ar"], "status": "blocked",
                               "reason": f"لا يمكن إيقاف قرية بها {used[vid]} نشاط — انقل الأنشطة أولاً"})
            else:
                report.append({"id": vid, "name_ar": row["name_ar"], "status": "inactive"})
            continue
        kept.append(admin_village_record(row))
        report.append({"id": vid, "name_ar": row["name_ar"], "status": "applied"})
    villages_data = dict(villages_data)
    villages_data["records"] = sorted(kept, key=lambda v: v["id"])
    return villages_data, report


def apply_admin_villages(rows, records, ctx):
    """Merge into villages.json data and refresh ctx village lookups."""
    data = load_json("data/geography/villages.json", {"metadata": {}, "records": []})
    data, report = merge_admin_villages(data, rows, records)
    ctx.villages = {v["id"]: v for v in data["records"]}
    ctx.place_names = [(norm(v["name_ar"]), v["name_ar"]) for v in ctx.villages.values()]
    ctx.place_names += [(norm(u["name_ar"]), u["name_ar"]) for u in ctx.units.values()]
    return data, report


def cmd_sync(args):
    report = {"mode": "sync", "skipped": False, "published_candidates": [], "held": [],
              "unchanged": [], "overrides_applied": [], "villages_applied": []}
    if args.input:
        with open(args.input, encoding="utf-8") as f:
            requests = json.load(f)
    else:
        url, key = supabase_env()
        if not url or not key:
            report["skipped"] = True
            report["reason"] = "SUPABASE_URL / SUPABASE_SERVICE_ROLE_KEY غير مضبوطة — لا تغيير"
            print(report["reason"])
            write_report(args, report)
            return 0
        requests = fetch_approved()

    ctx = Context()
    # Admin villages first, so approved requests in a new village convert.
    vstate = load_villages_state()
    if getattr(args, "villages_input", None):
        with open(args.villages_input, encoding="utf-8") as f:
            admin_villages = json.load(f)
    elif args.input:
        admin_villages = vstate["villages"]
    else:
        try:
            admin_villages = fetch_admin_villages()
        except Exception as ex:
            admin_villages = vstate["villages"]
            report["villages_note"] = f"تعذر جلب القرى الإدارية ({ex}) — أُعيد تطبيق آخر مجموعة معروفة"
    directory0 = load_json("data/businesses/records.json", {"records": []})["records"]
    villages_data, report["villages_applied"] = apply_admin_villages(
        admin_villages, directory0, ctx)
    contributions = load_contributions()
    directory = load_json("data/businesses/records.json", {"records": []})["records"]
    existing = directory + contributions["records"]
    taken = {r["contribution_id"]: r["id"] for r in contributions["records"] if r.get("contribution_id")}
    by_request = {r["contribution_id"]: r for r in contributions["records"]}

    for req in requests:
        request_no = req.get("request_no")
        # Owner data-completion (migration 027): linked to an existing
        # activity code; never converted into a new record (no duplicates)
        # and never auto-published. The admin applies accepted data to the
        # existing record manually, then closes the request.
        if (req.get("payload") or {}).get("نوع الطلب") == "تكملة بيانات نشاط":
            report["held"].append({"request_no": request_no,
                "reason": "طلب تكملة بيانات مرتبط بنشاط موجود — يطبقه الأدمن يدوياً على السجل نفسه"})
            continue
        record, reason = convert(req, ctx, existing, taken)
        if reason:
            report["held"].append({"request_no": request_no, "reason": reason})
            continue
        if by_request.get(request_no) == record:
            report["unchanged"].append(request_no)
        else:
            by_request[request_no] = record
            existing.append(record)
            report["published_candidates"].append(
                {"request_no": request_no, "business_id": record["id"],
                 "name_ar": record["name_ar"], "category_slug": record["category_slug"],
                 "url": f"{BASE_URL}/business/{record['id']}/"})

    contributions["records"] = sorted(by_request.values(), key=lambda r: r["id"])

    # Admin overrides: fetch current set; if the table is not applied yet
    # (migration 007 pending) keep re-applying the last known set instead
    # of failing the whole publish run.
    state = load_overrides_state()
    if getattr(args, "overrides_input", None):
        with open(args.overrides_input, encoding="utf-8") as f:
            overrides = json.load(f)
    elif args.input:
        overrides = state["overrides"]
    else:
        try:
            overrides = fetch_overrides()
        except Exception as ex:
            overrides = state["overrides"]
            report["overrides_note"] = f"تعذر جلب التجاوزات ({ex}) — أُعيد تطبيق آخر مجموعة معروفة"
    data = load_json("data/businesses/records.json", {"metadata": {}, "records": []})
    data = merge_contributions_into(data, contributions)
    data["records"], report["overrides_applied"], new_state = apply_overrides(
        data["records"], overrides, ctx, state)

    if not args.dry_run:
        save_json("data/geography/villages.json", villages_data)
        save_json(villages_state_path(), {"villages": admin_villages})
        save_json(contributions_path(), contributions)
        save_json(overrides_state_path(), new_state)
        report["records_total"] = save_records(data)
    write_report(args, report)
    print(json.dumps({k: (len(v) if isinstance(v, list) else v) for k, v in report.items()},
                     ensure_ascii=False))
    for h in report["held"]:
        print(f"HELD {h['request_no']}: {h['reason']}")
    return 0


def cmd_merge(args):
    ctx = Context()
    vstate = load_villages_state()
    directory0 = load_json("data/businesses/records.json", {"records": []})["records"]
    villages_data, villages_report = apply_admin_villages(
        vstate["villages"], directory0, ctx)
    save_json("data/geography/villages.json", villages_data)
    contributions = load_contributions()
    state = load_overrides_state()
    data = load_json("data/businesses/records.json", {"metadata": {}, "records": []})
    data = merge_contributions_into(data, contributions)
    data["records"], applied, new_state = apply_overrides(
        data["records"], state["overrides"], ctx, state)
    save_json(overrides_state_path(), new_state)
    total = save_records(data)
    print(json.dumps({"villages": len([v for v in villages_report if v["status"] == "applied"]),
                      "contributions": len(contributions["records"]),
                      "overrides": len([a for a in applied if a["status"] == "applied"]),
                      "records_total": total}, ensure_ascii=False))
    return 0


def fetch_text(url):
    req = urllib.request.Request(url, headers={"User-Agent": "mahalla-guide publish-bridge verify"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        # Unescape so a name containing & or " matches its rendered page
        # (&amp; / &quot;); one such record (…Clinic ") failed verify-live
        # deterministically and rolled back a whole 112-record batch.
        return resp.status, html.unescape(resp.read().decode("utf-8", "replace"))


def cmd_verify_live(args):
    import time
    contributions = load_contributions()
    targets = contributions["records"]
    override_checks = []
    village_checks = []
    if args.report and os.path.exists(args.report):
        with open(args.report, encoding="utf-8") as f:
            rep = json.load(f)
        cand = {c["business_id"] for c in rep.get("published_candidates", [])}
        if cand:
            targets = [r for r in targets if r["id"] in cand]
        else:
            targets = []
        override_checks = [o for o in rep.get("overrides_applied", [])
                           if o.get("status") == "applied"]
        village_checks = [v for v in rep.get("villages_applied", [])
                          if v.get("status") == "applied"]
    if not targets and not override_checks and not village_checks:
        print("لا مساهمات أو تجاوزات للفحص الحي")
        return 0
    failures = []
    for attempt in range(1, args.retries + 1):
        failures = []
        try:
            _, search_index = fetch_text(f"{BASE_URL}/data/search-index.json")
            _, sitemap = fetch_text(f"{BASE_URL}/sitemap.xml")
        except Exception as ex:
            failures.append(f"فهرس البحث/sitemap: {ex}")
            search_index = sitemap = ""
        for r in targets:
            try:
                status, page = fetch_text(f"{BASE_URL}/business/{r['id']}/")
                if status != 200 or r["name_ar"] not in page:
                    failures.append(f"{r['id']}: صفحة النشاط لا تحمل الاسم")
                _, cat = fetch_text(f"{BASE_URL}/category/{r['category_slug']}/")
                if r["id"] not in cat and r["name_ar"] not in cat:
                    failures.append(f"{r['id']}: غير ظاهر في صفحة القطاع")
            except Exception as ex:
                failures.append(f"{r['id']}: {ex}")
            if r["id"] not in search_index:
                failures.append(f"{r['id']}: غير موجود في فهرس البحث")
            if f"/business/{r['id']}/" not in sitemap:
                failures.append(f"{r['id']}: غير موجود في sitemap")
        for v in village_checks:
            try:
                status, page = fetch_text(f"{BASE_URL}/village/{v['id']}/")
                if status != 200 or (v.get("name_ar") and v["name_ar"] not in page):
                    failures.append(f"{v['id']}: صفحة القرية لا تحمل الاسم")
            except Exception as ex:
                failures.append(f"{v['id']}: {ex}")
            # Empty villages are intentionally noindex + out of sitemap (SEO);
            # only require sitemap presence when the page is indexable.
            if f"/village/{v['id']}/" not in sitemap and "noindex" not in page:
                failures.append(f"{v['id']}: القرية غير موجودة في sitemap")
        for o in override_checks:
            bid = o["business_id"]
            if o["action"] == "delete" or o.get("active") is False:
                try:
                    status, _ = fetch_text(f"{BASE_URL}/business/{bid}/")
                    failures.append(f"{bid}: صفحة المحذوف/غير النشط ما زالت حية ({status})")
                except Exception:
                    pass  # 404/gone is the expected outcome
                if bid in search_index:
                    failures.append(f"{bid}: المحذوف/غير النشط ما زال في فهرس البحث")
                if f"/business/{bid}/" in sitemap:
                    failures.append(f"{bid}: المحذوف/غير النشط ما زال في sitemap")
            else:
                try:
                    status, page = fetch_text(f"{BASE_URL}/business/{bid}/")
                    if status != 200 or (o.get("name_ar") and o["name_ar"] not in page):
                        failures.append(f"{bid}: صفحة المعدّل لا تحمل الاسم الجديد")
                except Exception as ex:
                    failures.append(f"{bid}: {ex}")
        if not failures:
            print(f"الفحص الحي نجح لـ {len(targets)} نشاطاً و{len(override_checks)} تجاوزاً")
            return 0
        print(f"محاولة {attempt}: " + "؛ ".join(failures))
        if attempt < args.retries:
            time.sleep(args.delay)
    return 1


def cmd_mark(args):
    url, key = supabase_env()
    if not url or not key:
        print("أسرار Supabase غير مضبوطة — لم تُحدّث أي حالة")
        return 0
    contributions = load_contributions()
    now = datetime.datetime.now(datetime.timezone.utc).isoformat()
    for r in contributions["records"]:
        request_no = r.get("contribution_id")
        if not request_no:
            continue
        body = {"status": PUBLISHED, "published_business_id": r["id"],
                "published_url": f"{BASE_URL}/business/{r['id']}/", "published_at": now}
        q = urllib.parse.urlencode({"request_no": f"eq.{request_no}", "status": f"eq.{APPROVED}"})
        try:
            supabase_request("PATCH", f"/rest/v1/requests?{q}", body)
        except Exception:
            # Migration 004 may not be applied yet: update status only.
            supabase_request("PATCH", f"/rest/v1/requests?{q}", {"status": PUBLISHED})
            print(f"{request_no}: حُدّثت الحالة فقط (أعمدة published_* غير موجودة بعد — طبّق migration 004)")
            continue
        print(f"{request_no}: تم النشر {r['id']}")
    return 0


def write_report(args, report):
    if getattr(args, "report", None):
        with open(args.report, "w", encoding="utf-8") as f:
            json.dump(report, f, ensure_ascii=False, indent=2)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="mode", required=True)
    s = sub.add_parser("sync"); s.add_argument("--input"); s.add_argument("--report")
    s.add_argument("--overrides-input"); s.add_argument("--villages-input")
    s.add_argument("--dry-run", action="store_true"); s.set_defaults(fn=cmd_sync)
    m = sub.add_parser("merge"); m.set_defaults(fn=cmd_merge)
    v = sub.add_parser("verify-live"); v.add_argument("--report")
    v.add_argument("--retries", type=int, default=10); v.add_argument("--delay", type=int, default=30)
    v.set_defaults(fn=cmd_verify_live)
    k = sub.add_parser("mark"); k.set_defaults(fn=cmd_mark)
    args = ap.parse_args()
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
