# -*- coding: utf-8 -*-
"""Favorites (user request 2026-12-29): activities + articles saved on-device."""
import os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def read(p): return open(os.path.join(ROOT, p), encoding="utf-8").read()

js = read("assets/js/main.js")
for needle in ("mg-favorites-v1", "أضف للمفضلة", "في المفضلة", "مفضلتي",
               "data-fav-list", "data-fav-remove", "data-fav-clear",
               "/business/", "/blog/"):
    assert needle in js, needle
# suggest page must not get a favorite button; stored urls are path-validated
assert '"suggest"' in js and "business\\/b[0-9]+" in js

page = read("favorites/index.html")
assert "data-fav-list" in page and "مفضلتي" in page and "assets/js/main.js" in page
assert "noindex" in page  # personal page stays out of search/sitemap

builder = read("scripts/build_pages.py")
assert 'write("favorites/index.html"' in builder and "data-fav-list" in builder
print("test_favorites OK")
