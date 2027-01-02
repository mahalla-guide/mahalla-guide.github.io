# -*- coding: utf-8 -*-
"""SEO package 2027-01-02: sitemap villages, titles/meta, schema, lazy map, short brand.
Static checks on generators + homepage; generated pages are verified live after publish."""
import pathlib, re
root = pathlib.Path(__file__).resolve().parents[1]
pages = (root / 'scripts/build_pages.py').read_text(encoding='utf-8')
direc = (root / 'scripts/build_directory.py').read_text(encoding='utf-8')
site = (root / 'scripts/build_site.py').read_text(encoding='utf-8')
bridge = (root / 'scripts/publish_bridge.py').read_text(encoding='utf-8')
index = (root / 'index.html').read_text(encoding='utf-8')

# 3) sitemap: all villages from written pages, empty ones not skipped/noindex
assert 'if not recs: continue' not in pages
assert 'noindex=not _vb' not in pages
# 4) titles/meta: no [:300] truncation, sentence meta helper everywhere
assert '_intro[:300]' not in direc and '_vintro[:300]' not in pages and '_dintro[:300]' not in pages
assert 'def meta_desc' in pages and 'def meta_desc' in direc
assert '"المحلة الكبرى" in s["name_ar"]' in direc  # مصانع المحلة الكبرى بلا تكرار
# 9) schema
assert 'def item_list' in pages and '"numberOfItems": len(recs)' in pages
assert 'enumerate(recs)]' in direc and 'recs[:20]' not in direc
assert 'areaServed' in direc and 'openingHours' in direc and 'priceRange' in direc
# 11) lazy Leaflet: no eager link/script tags, IntersectionObserver loader
for s in (site, index):
    assert '<link rel="stylesheet" href="https://unpkg.com/leaflet' not in s
    assert '<script src="https://unpkg.com/leaflet' not in s
    assert 'IntersectionObserver' in s and 'OpenStreetMap contributors' in s
# 6) short brand visible in about
for s in (site, index):
    about = s[s.index('id="about"'):]
    assert '<strong>دليل المحلة</strong>' in about
# b02310 root cause: override location whitelist accepts coordinates/maps
assert '"coordinates", "google_maps_url"' in bridge
print('test_seo_package_20270102: OK')
