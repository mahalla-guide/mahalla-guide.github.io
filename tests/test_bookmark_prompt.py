# -*- coding: utf-8 -*-
"""Browser-bookmark prompt (user request 2026-12-29): save the guide itself
in the browser's favorites. Browsers forbid programmatic bookmarking, so a
nav button opens a short per-device guide instead."""
import os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def read(p): return open(os.path.join(ROOT, p), encoding="utf-8").read()

js = read("assets/js/main.js")
for needle in ("data-bookmark-guide", "احفظ الدليل", "أضف الدليل لمفضلة المتصفح",
               "إضافة إلى المفضلة", "Ctrl + D", "Command + D",
               "https://www.daleelelmahalla.com/", "showModal",
               "الصفحة الرئيسية للدليل"):
    assert needle in js, needle
# per-device detection: Android menu, iOS share sheet, macOS shortcut
for needle in ("Android", "iPhone", "maxTouchPoints"):
    assert needle in js, needle
# no legacy programmatic bookmark APIs
assert "AddFavorite" not in js and "sidebar.addPanel" not in js
print("test_bookmark_prompt OK")
