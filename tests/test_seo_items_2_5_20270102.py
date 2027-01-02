# -*- coding: utf-8 -*-
"""SEO items 2+5 (2027-01-02): blog brand de-confliction + standalone /about/.
Static checks on generators + repo blog data; generated pages verified live
after the publish bridge rebuilds. Supabase still holds the old article
titles, so the approved titles are pinned in build_blog (TITLE_OVERRIDES)
and must survive sync() overwriting posts.json."""
import json, pathlib
root = pathlib.Path(__file__).resolve().parents[1]
blog = (root / 'scripts/build_blog.py').read_text(encoding='utf-8')
pages = (root / 'scripts/build_pages.py').read_text(encoding='utf-8')
site = (root / 'scripts/build_site.py').read_text(encoding='utf-8')
direc = (root / 'scripts/build_directory.py').read_text(encoding='utf-8')
add = (root / 'scripts/build_add.py').read_text(encoding='utf-8')
posts = {p['slug']: p for p in json.loads(
    (root / 'data/blog/posts.json').read_text(encoding='utf-8'))['records']}

T1 = 'مدينتك وقراها في مكان واحد — كيف تستخدم دليل المحلة الكبرى'
T2 = 'أرقام وعناوين المحلات والمطاعم والعيادات — كيف تجدها في دليل المحلة الكبرى'
# 2) pinned titles in generator + repo copy; brand once, never leading
for slug, title in [('daleel-el-mahalla-city-and-villages', T1),
                    ('daleel-el-mahalla-shops-clinics-restaurants', T2)]:
    assert title in blog and posts[slug]['title'] == title
    assert title.count('دليل المحلة الكبرى') == 1
    assert not title.startswith('دليل المحلة الكبرى')
    # first body mention is inside the first 100 words (home-link target)
    assert 'دليل المحلة الكبرى' in ' '.join(posts[slug]['body'].split()[:100])
assert 'apply_title_overrides(merged)' in blog          # _save: repo copy
assert 'apply_title_overrides([dict(p) for p in sync()' in blog  # render/DB
assert 'link_home_in_body(p)' in blog
assert '"[دليل المحلة الكبرى]("+BASE+"/)"' in blog
# article <title> has no generated brand suffix; suggest page keeps its own
assert 'page(p["title"],' in blog
assert 'p["title"]+" | دليل المحلة الكبرى"' not in blog
assert 'اقترح مقالاً | دليل المحلة الكبرى' in blog
# canonical stays self-referential per article
assert "2,f'blog/{p[\"slug\"]}/'," in blog
assert '<link rel="canonical" href="{BASE}/{path}">' in blog

# 5) /about/ built by build_pages (=> in sitemap via written list)
assert 'write("about/index.html", about)' in pages
assert '"about/"' in pages and 'عن الدليل | دليل المحلة الكبرى' in pages
# dynamic count + Cairo date, never hardcoded
assert 'len(load("data/businesses/records.json"))' in pages
assert 'ZoneInfo("Africa/Cairo")' in pages or '_ZI("Africa/Cairo")' in pages
assert 'آخر تحديث لبيانات الدليل' in pages
assert 'info@daleelelmahalla.com' in pages
# Organization identity, unified @id with homepage WebSite/publisher
for s in (pages, site):
    assert '/#organization' in s and '/#website' in s
    assert '"دليل المحلة", "Mahalla El-Kubra Guide"' in s
    assert 'https://github.com/mahalla-guide/mahalla-guide.github.io' in s
    assert 'logo-icon.png' in s
assert 'foundingDate' not in pages and 'founder' not in pages
# no source/methodology talk in the about block
about_block = pages[pages.index('# ---------- /about/'):pages.index('# ---------- /favorites/')]
for bad in ['مصادر البيانات', 'منهجية', 'OpenStreetMap', 'Overture', 'Wikidata']:
    assert bad not in about_block, bad
# footer «عن الدليل» in every generator
for name, s in [('blog', blog), ('pages', pages), ('site', site),
                ('directory', direc), ('add', add)]:
    assert 'about/">عن الدليل</a>' in s, name
print('test_seo_items_2_5_20270102: OK')
