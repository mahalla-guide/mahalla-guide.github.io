# -*- coding: utf-8 -*-
"""SEO safe-8 audit fixes (2027-01-02): combo links, Overture leak,
honest lastmod, ItemList cap, favicon/lang/year, sameAs, suggest noindex,
popular-search links. Yusuf approved best-practice execution."""
import json, os, re
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def read(p): return open(os.path.join(ROOT, p), encoding="utf-8").read()

def test_no_overture_leak_public():
    for p in ("business/b90666/index.html", "business/b90750/index.html",
              "business/b90808/index.html", "categories/index.html"):
        assert "Overture" not in read(p), p
    src = read("scripts/build_directory.py")
    assert "def public_specialty" in src

def test_activity_links_sector_area():
    # b00479 مركز تبارك: health-medical in a combo area after reclassify;
    # at minimum some activity pages must link a category/<sector>/<area>/ page.
    hits = 0
    bdir = os.path.join(ROOT, "business")
    for d in os.listdir(bdir)[:400]:
        f = os.path.join(bdir, d, "index.html")
        if os.path.exists(f) and re.search(r'href="\.\./\.\./category/[^"/]+/(n00[12]|v\d+)/"', read(f"business/{d}/index.html")):
            hits += 1
    assert hits > 50, hits

def test_honest_lastmod_and_suggest_excluded():
    sm = read("sitemap.xml")
    assert "2026-12-09" not in sm
    assert "/blog/suggest/" not in sm
    home = re.search(r"<loc>https://www\.daleelelmahalla\.com/</loc><lastmod>([^<]+)</lastmod>", sm)
    assert home and home.group(1) >= "2027-01-02"

def test_itemlist_capped_50():
    page = read("category/trade-shopping/index.html")
    m = re.search(r'"@type": "ItemList".*?"itemListElement": \[(.*?)\]\}', page, re.S)
    assert m and m.group(1).count('"ListItem"') <= 50
    assert '"numberOfItems": 992' in page or '"numberOfItems":992' in page

def test_favicon_lang_year_sameas():
    assert os.path.getsize(os.path.join(ROOT, "favicon.ico")) > 0
    for p in ("index.html", "about/index.html", "categories/index.html",
              "blog/suggest/index.html"):
        h = read(p)
        assert 'lang="ar-EG"' in h, p
        assert "© 2026" not in h, p
    assert "facebook.com/daleelelmahalla" in read("index.html")
    assert "facebook.com/daleelelmahalla" in read("about/index.html")

def test_suggest_noindex():
    assert "noindex" in read("blog/suggest/index.html")

def test_popular_search_links():
    for p in ("categories/index.html", "about/index.html"):
        h = read(p)
        assert "مطاعم المحلة الكبرى" in h and "بحث شائع" in h, p
