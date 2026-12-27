# -*- coding: utf-8 -*-
"""Standing rule (Yusuf, 2026-12-27): «أي نشاط به جوال اعتمده للنشر
أوتوماتيك وابعتلي تقرير» — a source proposal (daily_osm / daily_overture /
wikidata) that carries an Egyptian MOBILE number is auto-approved for
publishing (status «معتمد للنشر» at insert time) instead of waiting as
«جديد», and every run reports what was auto-approved and what was held.

Safety rails (never weakened by the rule):
- Mobile only: 01[0125] + 8 digits, in 0 / +20 / 0020 writing. Landlines
  (040…) and foreign/short numbers do NOT auto-approve.
- Bridge-convertible only: the exact publish_bridge.convert() check must
  succeed against the current directory + contributions + records already
  auto-approved in this batch. Any hold (unknown sector/area, specialty
  vs sector, address vs area, duplicate name/phone/nearby) keeps the
  proposal «جديد» for Yusuf, with the hold reason in the run report.
  Dedupe in classify() has already run before this step.
- Phone consent must not be an explicit «لا» (source proposals carry
  «نعم» for source-published numbers per Yusuf 2026-12-27).
- Nothing here publishes directly: «معتمد للنشر» enters the existing
  publish bridge (validate gate, live verification, then «تم النشر»),
  triggered by the workflow dispatch step or the 5-minute schedule.
- Report: workflow step summary section + the existing insert email to
  info@daleelelmahalla.com (payload carries «حالة الاعتماد»).
"""
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import publish_bridge as pb

APPROVED_STATUS = pb.APPROVED  # «معتمد للنشر»
NEW_STATUS = "جديد"
RULE_NOTE = "اعتماد تلقائي — نشاط به جوال (قاعدة يوسف 2026-12-27)"
MOBILE_RE = re.compile(r"^01[0125]\d{8}$")


def _digits(s):
    return re.sub(r"\D", "", str(s or ""))


def egyptian_mobile(value):
    """Return the normalized 01xxxxxxxxx mobile in `value`, else None.
    Accepts several numbers separated by ; , / and +20/0020/0 writings;
    Arabic-Indic digits are folded first."""
    text = str(value or "").translate(str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789"))
    for part in re.split(r"[;,/]", text):
        d = _digits(part)
        if d.startswith("0020"):
            d = "0" + d[4:]
        elif d.startswith("20") and len(d) == 12:
            d = "0" + d[2:]
        if MOBILE_RE.match(d):
            return d
    return None


def apply_auto_approval(proposals, existing_records, ctx=None):
    """Mutate proposal rows in place. Returns (auto_approved, held) lists
    of report entries {request_no, name, area[, reason]}. Proposals
    without a mobile stay «جديد» untouched and are not listed as held."""
    ctx = ctx or pb.Context()
    existing = list(existing_records or [])
    taken_ids = {}
    auto_approved, held = [], []
    for row in proposals:
        payload = row.get("payload") or {}
        phone = pb.pick(payload, "phone")
        if not egyptian_mobile(phone):
            continue
        entry = {"request_no": row.get("request_no"),
                  "name": row.get("business_name") or pb.pick(payload, "name"),
                  "area": pb.pick(payload, "location")}
        if not pb.phone_consent(payload):
            held.append({**entry, "reason": "موافقة نشر الهاتف ليست «نعم» — يحتاج قرار المشرف"})
            continue
        record, reason = pb.convert(row, ctx, existing, taken_ids)
        if record is None:
            held.append({**entry, "reason": reason})
            continue
        row["status"] = APPROVED_STATUS
        row["reviewer_note"] = RULE_NOTE
        payload["حالة الاعتماد"] = ("معتمد للنشر تلقائياً (به جوال) — "
                                    "سيظهر بعد دورة جسر النشر والتحقق الحي")
        # Later proposals in this batch must dedupe against this one too.
        existing.append(record)
        auto_approved.append(entry)
    return auto_approved, held


def report_section(auto_approved, held):
    """Markdown report for the workflow step summary (Yusuf's report)."""
    lines = ["", "### تقرير الاعتماد التلقائي (نشاط به جوال)", "",
             f"- اعتُمد تلقائياً للنشر: {len(auto_approved)}",
             f"- به جوال لكن محتجَز للمراجعة (تعارض/تكرار): {len(held)}",
             "- الباقي بلا جوال يبقى «جديد» لمراجعة المشرف.",
             "- إيميل كل مقترح يصل info@daleelelmahalla.com عبر مشغّل الإشعارات القائم."]
    if auto_approved:
        lines += ["", "المعتمدة تلقائياً:"]
        lines += [f"- {e['name']} — {e['area']} — {e['request_no']}"
                  for e in auto_approved]
    if held:
        lines += ["", "المحتجزة للمراجعة:"]
        lines += [f"- {e['name']} — {e['request_no']} — {e['reason']}"
                  for e in held]
    return lines
