# -*- coding: utf-8 -*-
"""Shared proposal pipeline for trusted open sources (Overture, Wikidata).

Same rules as the daily OpenStreetMap update: candidates become review
proposals in Supabase public.requests; Yusuf's 2026-12-27 rule
(scripts/auto_approve.py) auto-approves («معتمد للنشر») a proposal that
carries an Egyptian mobile and passes the publish-bridge conversion check
with no conflict/duplicate, reported in the run summary; the rest stay
«جديد» for review and nothing bypasses the publish bridge;
anti-duplication by source element id, normalized name, normalized phone,
and proximity+similar-name against the directory, contributions, override
snapshots and every existing request (any status). Accepted candidates
join the indexes immediately. Cap per run (default 20); the remainder is
reported and picked up by later runs. Inserting a request fires the
existing notification trigger (email to info@daleelelmahalla.com).
"""
import datetime, hashlib, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import auto_approve
import daily_source_update as dsu

NEW_STATUS = "جديد"
DEFAULT_CAP = 20
ELEMENT_KEY = "معرف عنصر المصدر"
COORDS_KEY = dsu.COORDS_KEY


def load_directory():
    records = dsu.load_json("data/businesses/records.json", {"records": []})["records"]
    contributions = dsu.load_json("data/businesses/contributions.json", {"records": []})["records"]
    ov = dsu.load_json("data/businesses/overrides-applied.json", {}) or {}
    known = {r.get("id") for r in records} | {r.get("id") for r in contributions}
    for bid, original in (ov.get("originals") or {}).items():
        if original and bid not in known:
            records.append(original)
    return records, contributions


def request_no_for(source, element, today):
    digest = hashlib.md5(f"{source}:{element}".encode("utf-8")).hexdigest().upper()
    suffix = re.sub(r"[^A-Z0-9]", "", digest)[:5]
    return f"MG-{today.replace('-', '')}-{suffix}"


def classify(candidates, source, records, contributions, existing_requests,
             anchor_list, cap, today, sub_names=None):
    """candidates: dicts with element,name,sector,sub,lat,lon and optional
    phone,website,address,description,source_label,extra(dict payload),
    specialty_text. Returns (report, proposal rows)."""
    sub_names = sub_names if sub_names is not None else dsu.subcategory_names()
    directory = list(records) + list(contributions)
    by_element = {}
    for r in directory:
        for key in ("overture_id", "wikidata_id", "osm_element"):
            if r.get(key):
                by_element[str(r[key])] = r
        for s in r.get("sources") or []:
            if isinstance(s, dict) and s.get("record_id"):
                by_element.setdefault(str(s["record_id"]), r)
    name_index, phone_index, geo_index = {}, {}, []

    def index_entry(name, phone, coords, ref):
        if name and dsu.norm(name):
            name_index.setdefault(dsu.norm(name), ref)
        pk = dsu.phone_key(phone)
        if pk:
            phone_index.setdefault(pk, ref)
        if coords:
            geo_index.append({"name": name, "lat": coords[0], "lon": coords[1], "ref": ref})

    for r in directory:
        coords = dsu.parse_coords((r.get("location") or {}).get("coordinates"))
        index_entry(r.get("name_ar"), (r.get("contact") or {}).get("phone"), coords,
                    {"type": "directory", "id": r.get("id"), "name": r.get("name_ar")})
    proposed = {}
    for req in existing_requests or []:
        payload = req.get("payload") or {}
        for key in (ELEMENT_KEY, dsu.OSM_ELEMENT_KEY):
            if payload.get(key):
                proposed[str(payload[key])] = req
        index_entry(dsu._request_name(req), dsu._request_phone(req),
                    dsu.parse_coords(payload.get(COORDS_KEY)),
                    {"type": "request", "id": req.get("request_no"),
                     "name": dsu._request_name(req)})

    report = {"source": source, "fetched": len(candidates), "in_scope": 0,
              "out_of_scope": 0, "already_in_directory": 0, "already_proposed": 0,
              "duplicates": [], "new_candidates": 0, "proposals": [],
              "remainder_over_cap": 0}
    accepted, seen = [], set()
    for c in candidates:
        el = str(c["element"])
        if el in seen:
            continue
        seen.add(el)
        if el in by_element:
            report["already_in_directory"] += 1
            continue
        anchor, dist = dsu.nearest_anchor(c, anchor_list)
        if dist > dsu.MAX_DISTANCE_KM:
            report["out_of_scope"] += 1
            continue
        report["in_scope"] += 1
        if el in proposed:
            report["already_proposed"] += 1
            continue
        dup = None
        ref = name_index.get(dsu.norm(c["name"]))
        if ref:
            dup = ("duplicate_name", ref, None)
        pk = dsu.phone_key(c.get("phone"))
        if not dup and pk and pk in phone_index:
            dup = ("duplicate_phone", phone_index[pk], None)
        if not dup:
            for g in geo_index:
                d_m = dsu.hav(c["lat"], c["lon"], g["lat"], g["lon"]) * 1000
                if d_m <= dsu.NEARBY_M and dsu.similar_name(c["name"], g["name"]):
                    dup = ("duplicate_nearby", g["ref"], round(d_m))
                    break
        if dup:
            entry = {"element": el, "name": c["name"], "reason": dup[0],
                     "matches_type": dup[1].get("type"), "matches_id": dup[1].get("id"),
                     "matches_name": dup[1].get("name")}
            if dup[2] is not None:
                entry["distance_m"] = dup[2]
            report["duplicates"].append(entry)
            continue
        accepted.append((c, anchor, dist))
        index_entry(c["name"], c.get("phone"), (c["lat"], c["lon"]),
                    {"type": "candidate", "id": el, "name": c["name"]})

    report["new_candidates"] = len(accepted)
    proposals = []
    for c, anchor, dist in accepted[:cap]:
        area = "city-mahalla" if anchor[3] == "city" else anchor[4]
        area_name = "مدينة المحلة الكبرى" if anchor[3] == "city" else f"قرية {anchor[0]}"
        payload = {
            "اسم النشاط": c["name"],
            "القطاع": c["sector"],
            "المنطقة": area,
            "العنوان بالتفصيل": c.get("address") or
                f"{area_name} (لا عنوان مفصل في المصدر — الإسناد تلقائي بأقرب نقطة ويحتاج تأكيداً)",
            # Public description never names the data source (admin-only,
            # 2026-12-30); it stays in the «مصدر البيانات» payload field below.
            "وصف مختصر للنشاط": c.get("description") or f"نشاط في {area_name}.",
            "مصدر البيانات": c["source_label"],
            ELEMENT_KEY: str(c["element"]),
            "تاريخ الاستخراج": today,
            COORDS_KEY: f"{c['lat']:.7f},{c['lon']:.7f}",
            "إسناد المنطقة": (f"تلقائي بأقرب نقطة موسومة ({anchor[0]}، {dist:.1f} كم) "
                              "— يحتاج تأكيداً قبل الاعتماد"),
        }
        if c.get("sub") and c["sub"] in sub_names:
            payload["التخصص"] = sub_names[c["sub"]]
        else:
            payload["التخصص"] = "أخرى"
            payload["اكتب التخصص"] = c.get("specialty_text") or c["source_label"]
        if c.get("phone"):
            payload["رقم هاتف النشاط"] = c["phone"]
            # Yusuf (2026-12-27): source-published phones carry consent نعم;
            # the reviewer/admin can still hide it before/after approval.
            payload["موافقة نشر رقم الهاتف"] = "نعم"
            payload["ملاحظة مصدر الهاتف"] = (f"الرقم منشور أصلاً في {c['source_label']} "
                                              "(بيانات عامة)؛ راجعه قبل الاعتماد")
        else:
            payload["موافقة نشر رقم الهاتف"] = "لا"
        if c.get("website") and re.match(r"https?://", c["website"]):
            payload["الموقع أو صفحة فيسبوك"] = c["website"]
        payload.update(c.get("extra") or {})
        row = {"request_no": request_no_for(source, c["element"], today),
               "business_name": c["name"], "status": NEW_STATUS,
               "source": source, "payload": payload}
        proposals.append(row)
        report["proposals"].append({"request_no": row["request_no"],
                                     "element": str(c["element"]), "name": c["name"],
                                     "area": area})
    report["remainder_over_cap"] = max(0, len(accepted) - cap)
    auto, held = auto_approve.apply_auto_approval(proposals, directory)
    report["auto_approved"] = auto
    report["auto_approve_held"] = held
    status_by_no = {r["request_no"]: r["status"] for r in proposals}
    for entry in report["proposals"]:
        entry["status"] = status_by_no.get(entry["request_no"], NEW_STATUS)
    return report, proposals


def run(source, candidates, cap=DEFAULT_CAP, dry_run=False, today=None,
        existing_requests=None, anchor_list=None):
    today = today or datetime.date.today().isoformat()
    records, contributions = load_directory()
    anchor_list = anchor_list if anchor_list is not None else dsu.anchors()
    url, key = dsu.supabase_env()
    have_secrets = bool(url and key)
    note = None
    if existing_requests is None:
        if have_secrets:
            existing_requests = dsu.fetch_existing_requests()
        else:
            existing_requests = []
            note = ("ملاحظة: أسرار Supabase غير مضبوطة، فتخطّينا فحص الطلبات القائمة؛ "
                    "أعداد «مقترحة من قبل» قد تكون أقل من الحقيقة في هذا التشغيل التجريبي.")
    report, proposals = classify(candidates, source, records, contributions,
                                 existing_requests, anchor_list, cap, today)
    report["dry_run"] = bool(dry_run)
    report["date"] = today
    if note:
        report["note"] = note
    exit_code = 0
    if dry_run or not have_secrets:
        report["inserted"] = []
        if not dry_run and not have_secrets:
            report["note"] = "أسرار Supabase غير مضبوطة — لم تُدخل مقترحات"
    else:
        inserted, errors, skipped = [], [], []
        for row in proposals:
            try:
                dsu.supabase_request("POST", "/rest/v1/requests", row)
                inserted.append(row["request_no"])
            except Exception as ex:
                if dsu._is_unique_violation(ex):
                    skipped.append({"request_no": row["request_no"],
                                    "element": (row.get("payload") or {}).get(ELEMENT_KEY),
                                    "reason": "already_proposed"})
                else:
                    errors.append({"request_no": row["request_no"], "error": str(ex)})
        report["inserted"] = inserted
        report["insert_errors"] = errors
        report["insert_skipped_already_proposed"] = skipped
        if errors:
            exit_code = 1
    return report, proposals, exit_code


def markdown_summary(report, title):
    dup = report.get("duplicates", [])
    lines = [f"## {title}", "",
             f"- مرشحات جُلبت (مسماة ومصنفة): {report['fetched']}",
             f"- داخل النطاق: {report['in_scope']}، خارج النطاق (>6 كم): {report['out_of_scope']}",
             f"- موجودة أصلاً في الدليل: {report['already_in_directory']}",
             f"- مقترحة من قبل (أي حالة): {report['already_proposed']}",
             f"- تكرارات مُنعت (لم تُدخل): {len(dup)} "
             f"(اسم: {sum(1 for x in dup if x['reason']=='duplicate_name')}، "
             f"هاتف: {sum(1 for x in dup if x['reason']=='duplicate_phone')}، "
             f"قرب+تشابه اسم: {sum(1 for x in dup if x['reason']=='duplicate_nearby')})",
             f"- مرشحات جديدة: {report['new_candidates']}",
             f"- مقترحات هذا التشغيل: {len(report['proposals'])}"
             + (" (تجريبي — لم تُدخل)" if report.get("dry_run")
                else f"، أُدخلت: {len(report.get('inserted', []))}"),
             f"- متبقٍ فوق الحد: {report['remainder_over_cap']}"]
    if report.get("release"):
        lines.insert(2, f"- إصدار المصدر: {report['release']}")
    if report.get("note"):
        lines += ["", report["note"]]
    lines += auto_approve.report_section(report.get("auto_approved", []),
                                          report.get("auto_approve_held", []))
    if report["proposals"]:
        lines += ["", "### المقترحات", ""]
        lines += [f"- {p['name']} ({p['element']}) — {p['area']} — {p['request_no']}"
                  for p in report["proposals"]]
    return "\n".join(lines) + "\n"
