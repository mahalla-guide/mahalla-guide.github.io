# -*- coding: utf-8 -*-
"""SEO items 8+12 (2027-01-02): unique sector intros (>=250 words, real FAQ)
and sector x area pages (>=8 records, 100-150 word descriptions, links both
ways, sitemap). All expectations are recomputed from records.json."""
import json, pathlib, re, sys
from collections import Counter

root = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "scripts"))
import sector_content as sc

B = json.loads((root / "data/businesses/records.json").read_text(encoding="utf-8"))["records"]
CATS = json.loads((root / "data/categories/categories.json").read_text(encoding="utf-8"))["records"]
VIL = {v["id"]: v for v in json.loads(
    (root / "data/geography/villages.json").read_text(encoding="utf-8"))["records"]}
sitemap = (root / "sitemap.xml").read_text(encoding="utf-8")


def visible(html_text):
    txt = re.sub(r"<script.*?</script>", " ", html_text, flags=re.S)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", txt)).strip()


def sentences(text):
    return [s.strip() for s in re.split(r"(?<=[.؟])\s+", text) if len(s.split()) >= 4]


# ---- item 8: sector intros ----
intro_sentences = {}
for c in CATS:
    page = (root / "category" / c["slug"] / "index.html").read_text(encoding="utf-8")
    recs = [r for r in B if r["category_slug"] == c["slug"]]
    assert 'class="prose sector-intro"' in page, c["slug"]
    intro_html = page.split('class="prose sector-intro"', 1)[1].split("</section>", 1)[0]
    intro = visible(intro_html)
    assert len(intro.split()) >= 250, (c["slug"], len(intro.split()))
    # intro really is before the listing table
    assert page.index("sector-intro") < page.index('<table class="dt">'), c["slug"]
    # computed numbers, no invented superlatives, no source talk
    assert f"{len(recs)} سجلاً" in intro, c["slug"]
    for bad in ("الأكبر", "الأول في", "مصدر", "مصادر", "Overture", "OpenStreetMap"):
        assert bad not in intro, (c["slug"], bad)
    # FAQ: 3-5 visible questions + matching FAQPage schema
    questions = re.findall(r"<h3>([^<]*؟)</h3>", intro_html)
    assert 3 <= len(questions) <= 5, (c["slug"], questions)
    assert '"@type": "FAQPage"' in page, c["slug"]
    for q in questions:
        assert q in page.split("FAQPage", 1)[1], (c["slug"], q)
    for s in sentences(intro):
        assert s not in intro_sentences, ("duplicate sentence", s, intro_sentences.get(s), c["slug"])
        intro_sentences[s] = c["slug"]

# ---- item 12: sector x area pages ----
combos = sc.combos(B)
assert combos, "expected sector x area combos"
area_totals = Counter(sc.area_key(r) for r in B)
sector_totals = Counter(r["category_slug"] for r in B)
cat_names = {c["slug"]: c["name_ar"] for c in CATS}
desc_sentences = {}
for (slug, kind, aid), recs in combos.items():
    assert len(recs) >= 8, (slug, aid, len(recs))
    rel = root / "category" / slug / aid / "index.html"
    assert rel.exists(), rel
    page = rel.read_text(encoding="utf-8")
    h1 = sc.combo_title(slug, cat_names[slug], kind, aid, VIL)
    assert f"<h1>{h1}</h1>" in page, (slug, aid)
    assert f"<title>{h1} | دليل المحلة الكبرى</title>" in page, (slug, aid)
    desc = visible(re.search(r'class="combo-desc">(.*?)</p>', page, re.S).group(1))
    assert 100 <= len(desc.split()) <= 150, (slug, aid, len(desc.split()))
    assert f"{len(recs)} سجلاً" in desc, (slug, aid)
    for s in sentences(desc):
        assert s not in desc_sentences, ("duplicate combo sentence", s)
        desc_sentences[s] = (slug, aid)
    # links up to the sector and down to the district/village
    assert 'href="../"' in page, (slug, aid)
    area_href = f'href="../../../{"district" if kind == "district" else "village"}/{aid}/"'
    assert area_href in page, (slug, aid)
    # ItemList count matches the listing, page is in the sitemap
    assert f'"numberOfItems": {len(recs)}' in page, (slug, aid)
    assert f"https://www.daleelelmahalla.com/category/{slug}/{aid}/" in sitemap, (slug, aid)
    # linked from the sector page and from the district/village page
    sector_page = (root / "category" / slug / "index.html").read_text(encoding="utf-8")
    assert f'href="{aid}/"' in sector_page, (slug, aid)
    area_page = (root / ("district" if kind == "district" else "village") / aid
                 / "index.html").read_text(encoding="utf-8")
    assert f'href="../../category/{slug}/{aid}/"' in area_page, (slug, aid)

# no sector x area page below the threshold exists on disk
on_disk = {(p.parent.parent.name, p.parent.name)
           for p in (root / "category").glob("*/*/index.html")}
assert on_disk == {(slug, aid) for (slug, _k, aid) in combos}, on_disk

print(f"test_seo_items_8_12_20270102: OK ({len(CATS)} sectors, {len(combos)} sector x area pages)")
