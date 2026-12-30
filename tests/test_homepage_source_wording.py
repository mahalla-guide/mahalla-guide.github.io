# -*- coding: utf-8 -*-
"""Homepage wording: source is admin-only, so the homepage must not promise
a declared source per record. Approved wording 2026-12-30."""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APPROVED = "بيانات موثقة ومراجعة من إدارة الدليل، ويظهر للزائر ما تم اعتماده فقط."
BANNED = ("كل سجل بمصدر معلن", "كل سجل من مصدر معلن",
          "توثيق مصدر المعلومة", "المصادر الموثوقة المعلنة",
          "سجل بمصدر معلن")


def test_homepage_wording():
    for rel in ("scripts/build_site.py", "index.html"):
        text = open(os.path.join(ROOT, rel), encoding="utf-8").read()
        assert APPROVED in text, rel
        for bad in BANNED:
            assert bad not in text, (rel, bad)


if __name__ == "__main__":
    test_homepage_wording()
    print("ok")
