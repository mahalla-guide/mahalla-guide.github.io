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
    print("test_publish_bridge_holds: ok")


if __name__ == "__main__":
    main()
