# -*- coding: utf-8 -*-
"""Regression: deltawy batch holds + verify-live name escaping (2026-12-28).

- «خدمات الكمبيوتر» must match it-services exactly, not «الكمبيوتر» (trade)
  by substring/dict order; «الملابس الجاهزة» must match industry garments,
  not the longer textiles label containing it. 13 of the 14 held first-batch
  records were this false specialty/sector conflict.
- verify-live fetches unescaped HTML so a name with & or " matches its page;
  one «…Clinic "» record rolled back a whole 112-record batch three times.
"""
import html
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import publish_bridge as pb  # noqa: E402


def main():
    ctx = pb.Context()
    assert pb.match_specialty(ctx, "خدمات الكمبيوتر") == "it-services"
    assert pb.match_specialty(ctx, "الملابس الجاهزة") == "garments"
    assert pb.match_specialty(ctx, "الكمبيوتر") == "computers"
    assert pb.match_specialty(ctx, "الأدوات المنزلية") == "home-supplies"
    # A genuine cross-sector specialty still resolves to the other sector,
    # so convert() keeps holding it for Yusuf's decision.
    slug = pb.match_specialty(ctx, "الصيدليات")
    assert ctx.sub_sector[slug] == "health-medical"
    name = 'Dr / Mostafa Mohamed Aiad E.N.T Clinic "'
    page = "<h1>" + html.escape(name) + "</h1>"
    assert name not in page and name in html.unescape(page)
    # Drifted-import payloads: English keys only, category_label carrying
    # the Arabic label (or, wrongly, the slug) must still convert with
    # address/description/phone intact — never held, never dropped.
    base = {"name": "مخبز الاختبار", "specialty": "المخابز",
            "area": "city-mahalla", "address": "شارع البحر بجوار المدرسة",
            "description": "مخبز ينتج الخبز البلدي والحلويات الشرقية يومياً",
            "phone": "01055554444", "consent_publish_phone": "نعم",
            "data_source": "اختبار"}
    for label in ("المطاعم والأغذية", "food-restaurants"):
        req = {"request_no": "MG-TEST-DUAL", "business_name": base["name"],
               "source": "excel_import",
               "payload": dict(base, category_label=label)}
        rec, hold = pb.convert(req, ctx, [], {})
        assert hold is None, (label, hold)
        assert rec["category_slug"] == "food-restaurants", rec
        assert rec["location"]["address_text"] == base["address"]
        assert rec["description"] == base["description"]
        assert rec["contact"]["phone"] == base["phone"]
    # Simulated drifted RPC retaining only English desc/category/
    # address_text/website_url: convert must keep every field, website
    # in contact.website (not facebook), facebook_url in contact.facebook.
    en_only = {"name": "ارتكس الاختبار", "category": "industry-factories",
               "subcategory": "المعادن والماكينات", "area_id": "city-mahalla",
               "address_text": "10 شارع سعد محمد سعد، المحلة الكبرى",
               "desc": "ارتكس للتصدير والاستيراد والتوكيلات التجارية بالمحلة",
               "phone_number": "0402382543", "publish_phone": "نعم",
               "website_url": "https://artex-egypt.com",
               "hours": "يومياً 9 صباحاً – 5 مساءً", "source": "اختبار"}
    rec, hold = pb.convert({"request_no": "MG-TEST-EN", "source": "excel_import",
                            "payload": en_only}, ctx, [], {})
    assert hold is None, hold
    assert rec["category_slug"] == "industry-factories"
    assert rec["description"] == en_only["desc"]
    assert rec["location"]["address_text"] == en_only["address_text"]
    assert rec["contact"]["phone"] == "0402382543"
    assert rec["contact"]["website"] == "https://artex-egypt.com"
    assert rec["contact"]["facebook"] is None
    assert rec["working_hours"] == en_only["hours"]
    fb_only = dict(en_only, facebook_url="https://www.facebook.com/artex.example")
    del fb_only["website_url"]
    rec, hold = pb.convert({"request_no": "MG-TEST-EN2", "source": "excel_import",
                            "payload": fb_only}, ctx, [], {})
    assert hold is None, hold
    assert rec["contact"]["facebook"] == fb_only["facebook_url"]
    assert rec["contact"]["website"] is None
    # Phone/consent alias variants a drifted RPC may store instead:
    for pk, ck, cv in (("telephone", "phone_consent", True),
                       ("mobile", "consent", "نعم"),
                       ("contact_phone", "show_phone", "yes"),
                       ("business_phone", "publish_phone_consent", "موافق")):
        p2 = dict(en_only); del p2["phone_number"]; del p2["publish_phone"]
        p2[pk] = "0402239990"; p2[ck] = cv
        rec, hold = pb.convert({"request_no": "MG-TEST-ALIAS", "source": "excel_import",
                                "payload": p2}, ctx, [], {})
        assert hold is None, (pk, ck, hold)
        assert rec["contact"]["phone"] == "0402239990", (pk, ck, rec["contact"])
    # Any negative alias vetoes, even beside a yes (fail-closed).
    p3 = dict(en_only, phone_consent="لا")
    rec, hold = pb.convert({"request_no": "MG-TEST-VETO", "source": "excel_import",
                            "payload": p3}, ctx, [], {})
    assert hold is None and rec["contact"]["phone"] is None, rec["contact"]
    print("test_publish_bridge_holds: ok")


if __name__ == "__main__":
    main()
