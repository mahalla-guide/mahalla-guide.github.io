"""Main nav: 4 visible links + favorites (JS) + «المزيد» details menu.

All 9 links stay in the HTML for internal SEO; the secondary five
(الوحدات، الخريطة، تصفح وفلترة، المقالات، تواصل معنا) live inside a
<details class="nav-more"> in every generator and the homepage.
"""
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent
VISIBLE = ["الرئيسية", "الأنشطة", "القرى", "أضف نشاطك"]
MORE = ["الوحدات", "الخريطة", "تصفح وفلترة", "المقالات", "تواصل معنا"]
FILES = [
    "index.html",
    "scripts/build_site.py",
    "scripts/build_pages.py",
    "scripts/build_directory.py",
    "scripts/build_blog.py",
    "scripts/build_add.py",
]


def nav_block(text):
    m = re.search(r'<nav class="nav".*?</nav>', text, re.S)
    assert m, "main nav not found"
    return m.group(0)


def test_nav_structure_everywhere():
    for rel in FILES:
        nav = nav_block((ROOT / rel).read_text(encoding="utf-8"))
        head, sep, menu = nav.partition('<details class="nav-more">')
        assert sep, rel
        assert "<summary>المزيد</summary>" in menu, rel
        for label in VISIBLE:
            assert f">{label}</a>" in head, (rel, label)
            assert f">{label}</a>" not in menu, (rel, label)
        for label in MORE:
            assert f">{label}</a>" in menu, (rel, label)
            assert f">{label}</a>" not in head, (rel, label)


def test_nav_css_and_favorites_order():
    css = (ROOT / "assets/css/style.css").read_text(encoding="utf-8")
    assert ".nav-more-menu{" in css and "position:absolute" in css
    js = (ROOT / "assets/js/main.js").read_text(encoding="utf-8")
    # «مفضلتي» is inserted before «المزيد», so it stays visible.
    assert 'insertBefore(a, nav.querySelector(".nav-more"))' in js
