# -*- coding: utf-8 -*-
"""Homepage 'about' section: three bullets only, no source/coverage detail."""
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
build = (ROOT / "scripts/build_site.py").read_text(encoding="utf-8")
index = (ROOT / "index.html").read_text(encoding="utf-8")

for text in (build, index):
    about = text.split('id="about"', 1)[1].split("</section>", 1)[0]
    assert about.count("<li>") == 3, about
    assert "بيانات موثقة ومراجعة من إدارة الدليل" in about
    assert "لا نكتب بيانات اتصال أو عناوين من عندنا" in about
    assert "الحقول غير المتوفرة تُخفى" in about
    assert "الأولوية للمصادر الرسمية" not in about
    assert "حدود الدليل حالياً" not in about
    assert "الوقائع المصرية" not in about
    assert "Wikidata" not in about

print("test_homepage_about_simplify: OK")
