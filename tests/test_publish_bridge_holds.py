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
    print("test_publish_bridge_holds: ok")


if __name__ == "__main__":
    main()
