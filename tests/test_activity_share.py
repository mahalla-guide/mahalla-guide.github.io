# -*- coding: utf-8 -*-
"""Activity sharing (user request 2026-12-30): caption + native share on
every /business/ page, mirroring article sharing."""
import os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
js = open(os.path.join(ROOT, "assets/js/main.js"), encoding="utf-8").read()
share = js[js.index("مشاركة النشاط"):]
for needle in ("data-activity-share", "شارك النشاط", "مشاركة الآن",
               "navigator.share", "wa.me", "facebook.com/sharer",
               "twitter.com/intent", "t.me/share", "linkedin.com/sharing",
               "نسخ الكابشن والرابط",
               "👇 شوف التفاصيل وبيانات التواصل من هنا:",
               "القطاع", "التصنيف الفرعي", "المنطقة", "الحي / الشارع",
               "أنشطة مشابهة"):
    assert needle in share, needle
# Only activity pages get it, and the caption never carries the phone:
# contact details stay behind the link under consent/admin visibility.
assert r"\/business\/b[0-9]+" in share
assert "الهاتف" not in share
# User removed the caption header line 2026-12-30; keep it out.
assert "📍 نشاط من دليل المحلة الكبرى" not in share
# Neighbours survive: favorites still mounted from the same script.
assert "mg-favorites-v1" in js and "أضف للمفضلة" in js
print("test_activity_share OK")
