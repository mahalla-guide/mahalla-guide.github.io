# -*- coding: utf-8 -*-
"""Homepage single search 2027-01-02: no local-unit selector beside the
search box (it confused visitors); one search field + button only."""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _hero(text):
    i = text.index('<section class="hero">')
    return text[i:text.index("</section>", i)]


def test_homepage_single_search():
    gen = open(os.path.join(ROOT, "scripts/build_site.py"), encoding="utf-8").read()
    page = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
    for text in (gen, page):
        hero = _hero(text)
        assert "sel-unit" not in hero
        assert "اختر الوحدة" not in hero
        assert "<select" not in hero
        assert 'id="q"' in hero and "قولي بتدوّر على مين" in hero
        assert ">بحث</button>" in hero
    css = open(os.path.join(ROOT, "assets/css/style.css"), encoding="utf-8").read()
    assert ".sbox{" in css and "grid-template-columns:1fr auto" in css


if __name__ == "__main__":
    test_homepage_single_search()
    print("ok")
