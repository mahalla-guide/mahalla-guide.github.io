# -*- coding: utf-8 -*-
"""Internal-linking step 2027-01-02 (generators only; the publish
bridge rebuilds the pages):

1. Village/district pages link every sector present in the area --
   to the sector x area page when it exists (>=8 records), else to
   the sector page. A village like v041 (12 activities spread over
   many sectors, none reaching the combo threshold) previously had
   no sector links at all.
2. /blog/ and the end of every article carry a «بحث شائع في المحلة
   الكبرى» block linking restaurants/health/trade/factories plus all
   activities. Article text is untouched.
3. Homepage stats are centred and footer links are spaced (one link
   per <li> in the generator, flex gap in CSS).
"""
import ast
import html
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _read(rel):
    return open(os.path.join(ROOT, rel), encoding="utf-8").read()


def _extract(rel, names, namespace):
    """Exec only the named top-level defs/assignments from a generator
    (importing it would run the whole build)."""
    tree = ast.parse(_read(rel))
    keep = []
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name in names:
            keep.append(node)
        elif isinstance(node, ast.Assign) and any(
                isinstance(t, ast.Name) and t.id in names for t in node.targets):
            keep.append(node)
    assert len(keep) == len(names), (rel, names, len(keep))
    exec(compile(ast.Module(body=keep, type_ignores=[]), rel, "exec"), namespace)
    return namespace


class _SectorContent:
    @staticmethod
    def combo_title(slug, name, kind, aid, villages):
        return f"{name} في {aid}"


def test_village_sector_links():
    ns = _extract("scripts/build_pages.py", ["sector_area_links"], {
        "e": html.escape,
        "sector_content": _SectorContent,
        "V": {},
        "CAT_NAMES": {"education": "التعليم", "food-restaurants": "المطاعم والأغذية",
                      "health-medical": "الصحة"},
        # only education x v999 reaches the combo threshold
        "COMBOS": {("education", "village", "v999"): [{}] * 9},
    })
    fn = ns["sector_area_links"]
    recs = ([{"category_slug": "education"}] * 9
            + [{"category_slug": "food-restaurants"}]
            + [{"category_slug": "health-medical"}] * 2)
    out = fn("village", "v999", 2, recs)
    # combo sector -> combo page; others -> sector page, with counts
    assert 'href="../../category/education/v999/"' in out
    assert 'href="../../category/food-restaurants/"' in out
    assert 'href="../../category/health-medical/"' in out
    assert "category/food-restaurants/v999" not in out  # page does not exist
    assert '<span class="seat">9</span>' in out
    assert '<span class="seat">2</span>' in out
    # village with no combo at all still gets sector links (v041 case)
    out2 = fn("village", "v041", 2, [{"category_slug": "education"}] * 4)
    assert 'href="../../category/education/"' in out2
    # no records and no combos -> nothing
    assert fn("village", "v000", 2, []) == ""
    # call sites pass the area records
    gen = _read("scripts/build_pages.py")
    assert 'sector_area_links("village", v["id"], 2, vb)' in gen
    assert 'sector_area_links("district", d["id"], 2, db)' in gen


def test_blog_popular_search_links():
    ns = _extract("scripts/build_blog.py",
                  ["POPULAR_SECTORS", "popular_search_html"], {})
    fn = ns["popular_search_html"]
    for depth, base in ((1, "../"), (2, "../../")):
        out = fn(depth)
        assert "بحث شائع في المحلة الكبرى" in out
        for slug in ("food-restaurants", "health-medical",
                     "trade-shopping", "industry-factories"):
            assert f'href="{base}category/{slug}/"' in out, slug
        assert f'href="{base}categories/"' in out
    gen = _read("scripts/build_blog.py")
    assert "{cards}{popular_search_html(1)}" in gen          # /blog/ index
    assert "{share_html(p)}{popular_search_html(2)}" in gen  # article end


def test_homepage_stats_and_footer():
    css = _read("assets/css/style.css")
    assert ".stats .wrap{display:flex;flex-wrap:wrap;justify-content:center" in css
    assert ".stats .src{flex-basis:100%;text-align:center" in css
    assert ".ftr li{margin:4px 0;display:flex;flex-wrap:wrap;gap:4px 16px}" in css
    gen = _read("scripts/build_site.py")
    # one footer link per <li>: no two anchors glued in one item
    footer = gen[gen.index('<footer class="ftr">'):]
    for item in footer.split("<li>")[1:]:
        assert item.split("</li>")[0].count("<a ") <= 1, item[:120]


if __name__ == "__main__":
    test_village_sector_links()
    test_blog_popular_search_links()
    test_homepage_stats_and_footer()
    print("ok")
