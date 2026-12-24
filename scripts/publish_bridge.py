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

Secrets come from the environment only (SUPABASE_URL,
SUPABASE_SERVICE_ROLE_KEY) and are expected in GitHub Actions repo secrets.
Without them, sync/mark exit 0 with a clear notice and change nothing, so a
scheduled run never fails noisily before the secrets are configured.

Privacy: submitter name/contact and reviewer notes are never copied. The
business phone is published only with explicit consent in the payload.
Conflicts (address vs chosen area, specialty vs sector, local-unit/other area,
possible duplicate) hold that one request with a reason in the report; they
never silently reclassify and never block the rest of the batch.
"""
import argparse, datetime, json, math, os, re, sys, unicodedata, urllib.parse, urllib.request

ROOT = os.environ.get("SITE_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BASE_URL = "https://www.daleelelmahalla.com"
APPROVED = "معتمد للنشر"
PUBLISHED = "تم النشر"
RESERVED_ID_START = 90001

# Payload keys are the Arabic form labels (assets/js/form.js sends label->value);
# English field names are accepted too for future importers (e.g. Excel).
KEYS = {
    "name": ["اسم النشاط", "business_name", "name_ar", "name"],
    "category": ["القطاع", "category", "category_slug"],
    "specialty": ["التخصص (اختياري)", "التخصص", "specialty"],
    "location": ["المنطقة", "location", "area"],
    "address": ["العنوان بالتفصيل", "العنوان", "address"],
    "description": ["وصف مختصر للنشاط", "الوصف", "description"],
    "phone": ["رقم هاتف النشاط", "رقم هاتف النشاط (اختياري)", "رقم الهاتف", "phone"],
    "website": ["الموقع أو صفحة فيسبوك (اختياري)", "الموقع أو صفحة فيسبوك", "website", "facebook"],
    "consent_phone": ["موافقة نشر رقم الهاتف",
                      "أوافق على نشر رقم هاتف النشاط في الدليل بعد المراجعة (اختياري)",
                      "consent_publish_phone", "publish_phone"],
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


def convert(req, ctx, existing, taken_ids):
    """Return (record, None) or (None, hold_reason)."""
    payload = req.get("payload") or {}
    request_no = req.get("request_no") or pick(payload, "name")
    name = pick(payload, "name") or str(req.get("business_name") or "").strip()
    category = pick(payload, "category")
    specialty = pick(payload, "specialty")
    if specialty == "أخرى":
        specialty = str(payload.get("اكتب التخصص") or "").strip()
    location = pick(payload, "location")
    address = pick(payload, "address")
    description = pick(payload, "description")
    phone = pick(payload, "phone")
    consent = pick(payload, "consent_phone") in ("نعم", "true", "True", "1", "yes")
    website = pick(payload, "website")

    if not name:
        return None, "اسم النشاط مفقود"
    if category not in ctx.sectors:
        return None, f"قطاع غير معروف: {category or '(فارغ)'}"

    # Specialty that clearly belongs to another sector: hold, never reclassify.
    subcategory = None
    if specialty:
        ns = norm(specialty)
        for slug, sub_name in ctx.sub_names.items():
            nn = norm(sub_name)
            if len(nn) >= 4 and (nn in ns or ns in nn):
                if ctx.sub_sector[slug] != category:
                    return None, (f"تعارض تخصص/قطاع: التخصص «{specialty}» يطابق تصنيفاً فرعياً "
                                  f"في قطاع آخر ({ctx.sub_sector[slug]}) بينما القطاع المختار {category}")
                subcategory = slug
                break

    loc = {"area_type": None, "city": "المحلة الكبرى", "village_id": None,
           "hamlet_id": None, "district_id": None, "local_unit_id": None,
           "neighborhood": None, "street": None, "address_text": address or None,
           "coordinates": None, "google_maps_url": None}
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
    if website:
        if "facebook.com" in website:
            contact["facebook"] = website
        elif re.match(r"https?://", website):
            contact["website"] = website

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
        "working_hours": None,
        "services": [],
        "verification_status": "PUBLISHED",
        "sources": [{
            "name": f"مساهمة صاحب النشاط عبر نموذج الدليل — طلب {request_no}",
            "url": f"{BASE_URL}/add/",
            "license": None,
            "source_last_modified": date_part(req.get("reviewed_at"), today),
        }],
        "contribution_id": request_no,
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


def merge_into_records(contributions):
    data = load_json("data/businesses/records.json", {"metadata": {}, "records": []})
    records = data.get("records", [])
    contrib_ids = {r["contribution_id"] for r in contributions["records"]}
    kept = [r for r in records
            if r.get("contribution_id") not in contrib_ids
            and not (re.fullmatch(r"b9\d{4}", r.get("id") or "") and r.get("contribution_id"))]
    merged = kept + sorted(contributions["records"], key=lambda r: r["id"])
    data["records"] = merged
    if isinstance(data.get("metadata"), dict) and "record_count" in data["metadata"]:
        data["metadata"]["record_count"] = len(merged)
    save_json("data/businesses/records.json", data)
    return len(merged)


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


def cmd_sync(args):
    report = {"mode": "sync", "skipped": False, "published_candidates": [], "held": [], "unchanged": []}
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
    contributions = load_contributions()
    directory = load_json("data/businesses/records.json", {"records": []})["records"]
    existing = directory + contributions["records"]
    taken = {r["contribution_id"]: r["id"] for r in contributions["records"] if r.get("contribution_id")}
    by_request = {r["contribution_id"]: r for r in contributions["records"]}

    for req in requests:
        request_no = req.get("request_no")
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
    if not args.dry_run:
        save_json(contributions_path(), contributions)
        report["records_total"] = merge_into_records(contributions)
    write_report(args, report)
    print(json.dumps({k: (len(v) if isinstance(v, list) else v) for k, v in report.items()},
                     ensure_ascii=False))
    for h in report["held"]:
        print(f"HELD {h['request_no']}: {h['reason']}")
    return 0


def cmd_merge(args):
    contributions = load_contributions()
    total = merge_into_records(contributions)
    print(json.dumps({"contributions": len(contributions["records"]), "records_total": total},
                     ensure_ascii=False))
    return 0


def fetch_text(url):
    req = urllib.request.Request(url, headers={"User-Agent": "mahalla-guide publish-bridge verify"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.status, resp.read().decode("utf-8", "replace")


def cmd_verify_live(args):
    import time
    contributions = load_contributions()
    targets = contributions["records"]
    if args.report and os.path.exists(args.report):
        with open(args.report, encoding="utf-8") as f:
            cand = {c["business_id"] for c in json.load(f).get("published_candidates", [])}
        if cand:
            targets = [r for r in targets if r["id"] in cand]
    if not targets:
        print("لا مساهمات للفحص الحي")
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
        if not failures:
            print(f"الفحص الحي نجح لـ {len(targets)} نشاطاً")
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
