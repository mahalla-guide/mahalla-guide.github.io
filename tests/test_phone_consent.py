"""Regression: phone consent «لا» must never publish the phone.

Run: python3 tests/test_phone_consent.py
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import publish_bridge as pb

BASE = {
    "اسم النشاط": "معرض اختبار",
    "القطاع": "trade-shopping",
    "التخصص": "الأدوات المنزلية",
    "المنطقة": "v006",
    "العنوان بالتفصيل": "منشأة الأمراء، مقابل الوحدة المحلية",
    "وصف مختصر للنشاط": "وصف مختصر طويل بما يكفي لاجتياز الاختبار هنا",
    "رقم هاتف النشاط": "01000000000",
    "وسيلة تواصل معك (هاتف أو بريد)": "01000000000",
    "اسمك": "مقدم الطلب",
}


def convert(payload):
    ctx = pb.Context()
    record, reason = pb.convert(
        {"request_no": "MG-TEST-CONSENT", "payload": payload}, ctx, [], {})
    assert reason is None, reason
    return record


def main():
    # Explicit no under the form label: hidden.
    r = convert({**BASE, "موافقة نشر رقم الهاتف": "لا"})
    assert r["contact"]["phone"] is None, r["contact"]

    # Explicit no under the notification label variant: hidden.
    r = convert({**BASE, "موافقة نشر الهاتف": "لا"})
    assert r["contact"]["phone"] is None, r["contact"]

    # Conflicting variants: the negative vetoes any yes.
    r = convert({**BASE, "موافقة نشر الهاتف": "لا",
                 "consent_publish_phone": "نعم"})
    assert r["contact"]["phone"] is None, r["contact"]

    # No consent key at all: hidden (fail-closed), submitter contact
    # is never used as the business phone.
    payload = {k: v for k, v in BASE.items() if k != "رقم هاتف النشاط"}
    r = convert(payload)
    assert r["contact"]["phone"] is None, r["contact"]

    # Explicit yes still publishes.
    r = convert({**BASE, "موافقة نشر رقم الهاتف": "نعم"})
    assert r["contact"]["phone"] == "01000000000", r["contact"]

    # Admin override cannot reintroduce phone when consent is «لا».
    r = convert({**BASE, "موافقة نشر رقم الهاتف": "لا"})
    assert r["phone_consent"] is False
    ctx = pb.Context()
    out, applied, _ = pb.apply_overrides(
        [r], [{"business_id": r["id"], "action": "edit",
               "fields": {"contact": {"phone": "01000000000"}}}],
        ctx, {"overrides": [], "originals": {}})
    assert out[0]["contact"]["phone"] is None, out[0]["contact"]

    print("phone consent tests passed")


if __name__ == "__main__":
    main()
