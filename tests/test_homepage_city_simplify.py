# -*- coding: utf-8 -*-
"""Homepage city section simplified 2026-12-30: one clean line,
no Wikidata/coordinate source detail in the city section."""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BANNED = ("Q312723", "الإحداثيات التقريبية للمدينة",
          "حسب الصفحة الرسمية لمحافظة الغربية",
          "أسماؤها غير متوفرة من مصدر رسمي بعد")


def _city_section(text):
    i = text.index("دليل مدينة المحلة الكبرى")
    return text[i:text.index("</section>", i)]


def test_homepage_city_simplify():
    gen = open(os.path.join(ROOT, "scripts/build_site.py"), encoding="utf-8").read()
    page = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
    for text in (gen, page):
        city = _city_section(text)
        # District names link to their pages (2026-12-30); still one clean line.
        assert 'href="district/n001/"' in city and "حي أول" in city
        assert 'href="district/n002/"' in city and "حي ثانٍ" in city
        assert "و11 شياخة." in city
        for bad in BANNED:
            assert bad not in city, bad


if __name__ == "__main__":
    test_homepage_city_simplify()
    print("ok")
