"""Blog suggest: area is a pick-from-list <select>, not free typing."""
import json, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import build_blog

tpl = (ROOT / "scripts/blog_suggest.html").read_text(encoding="utf-8")
assert '<select name="area" required' in tpl
assert "<!--AREA_OPTIONS-->" in tpl
assert "datalist" not in tpl and 'list="areas"' not in tpl
assert "اختر المدينة أو القرية من القائمة" in tpl

opts = build_blog.area_options()
villages = json.load(open(ROOT / "data/geography/villages.json", encoding="utf-8"))["records"]
names = {v["name_ar"] for v in villages}
assert 'value="مدينة المحلة الكبرى"' in opts
for n in names:
    assert f'value="{n}"' in opts, n
assert opts.count("<option") == len(names) + 2  # city + villages + other
assert "<optgroup" in opts and "الوحدة المحلية:" in opts
print("test_blog_suggest_area ok", len(names), "villages")
