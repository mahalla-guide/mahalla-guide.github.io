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

    # Landline with consent under the phone_consent alias (drifted RPC
    # English keys) publishes unchanged, leading 040 intact.
    r = convert({**BASE, "رقم هاتف النشاط": "0402239990",
                 "phone_consent": "نعم"})
    assert r["contact"]["phone"] == "0402239990", r["contact"]
    assert r["phone_consent"] is True

    # Consent marker in desc (live RPC drops consent keys, keeps desc):
    # marker yes publishes and is stripped from the description.
    r = convert({**BASE, "وصف مختصر للنشاط":
                 BASE["وصف مختصر للنشاط"] + " [phone-consent:yes]"})
    assert r["contact"]["phone"] == "01000000000", r["contact"]
    assert "phone-consent" not in r["description"], r["description"]
    # Marker no hides; explicit «لا» vetoes marker yes.
    r = convert({**BASE, "وصف مختصر للنشاط":
                 BASE["وصف مختصر للنشاط"] + " [phone-consent:no]"})
    assert r["contact"]["phone"] is None, r["contact"]
    r = convert({**BASE, "موافقة نشر رقم الهاتف": "لا",
                 "وصف مختصر للنشاط":
                 BASE["وصف مختصر للنشاط"] + " [phone-consent:yes]"})
    assert r["contact"]["phone"] is None, r["contact"]

    # Admin override cannot silently reintroduce phone when consent is
    # «لا»: a legacy override without the toggle stays hidden.
    r = convert({**BASE, "موافقة نشر رقم الهاتف": "لا"})
    assert r["phone_consent"] is False
    ctx = pb.Context()

    def override(record, fields):
        out, applied, _ = pb.apply_overrides(
            [record], [{"business_id": record["id"], "action": "edit",
                        "fields": fields}],
            ctx, {"overrides": [], "originals": {}})
        assert applied[0]["status"] == "applied", applied
        return out[0]

    out = override(r, {"contact": {"phone": "01000000000"}})
    assert out["contact"]["phone"] is None, out["contact"]
    assert out["phone_consent"] is False

    # Admin authority: explicitly switching «إظهار رقم الهاتف للزوار»
    # ON (fields.phone_consent True) publishes the admin-entered phone
    # even though the submitter said «لا», and records the decision.
    out = override(r, {"contact": {"phone": "01000000000"},
                       "phone_consent": True})
    assert out["contact"]["phone"] == "01000000000", out["contact"]
    assert out["phone_consent"] is True

    # Toggle OFF hides the phone even when consent was «نعم».
    r_yes = convert({**BASE, "موافقة نشر رقم الهاتف": "نعم"})
    out = override(r_yes, {"contact": {"phone": "01000000000"},
                           "phone_consent": False})
    assert out["contact"]["phone"] is None, out["contact"]
    assert out["contact"]["whatsapp"] is None, out["contact"]
    assert out["phone_consent"] is False

    # Toggle ON with no phone entered publishes nothing.
    out = override(r, {"contact": {"phone": None}, "phone_consent": True})
    assert out["contact"]["phone"] is None, out["contact"]

    # Legacy override on an already-public phone (consent «نعم», or a
    # public-source record with no consent flag) keeps showing it.
    out = override(r_yes, {"contact": {"phone": "01000000000"}})
    assert out["contact"]["phone"] == "01000000000", out["contact"]
    r_pub = convert({**BASE, "موافقة نشر رقم الهاتف": "نعم"})
    del r_pub["phone_consent"]
    out = override(r_pub, {"contact": {"phone": "01000000000"}})
    assert out["contact"]["phone"] == "01000000000", out["contact"]

    # Non-boolean toggle is rejected, never guessed.
    out_list, applied, _ = pb.apply_overrides(
        [r], [{"business_id": r["id"], "action": "edit",
               "fields": {"contact": {"phone": "01000000000"},
                          "phone_consent": "yes"}}],
        ctx, {"overrides": [], "originals": {}})
    assert applied[0]["status"] == "rejected", applied
    assert out_list[0]["contact"]["phone"] is None, out_list[0]["contact"]

    print("phone consent tests passed")


if __name__ == "__main__":
    main()
