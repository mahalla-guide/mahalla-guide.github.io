# -*- coding: utf-8 -*-
"""Categories page cards: name + activity count only, like the homepage."""
import collections, json, pathlib, re

ROOT = pathlib.Path(__file__).resolve().parent.parent
build = (ROOT / "scripts/build_directory.py").read_text(encoding="utf-8")
page = (ROOT / "categories/index.html").read_text(encoding="utf-8")

# Generator: /categories/ cards carry only the activity count.
block = build.split("# ---- /categories/ ----", 1)[1].split("page = head(", 1)[0]
assert "_activity_count" in block
assert "سجل بمصدر معلن" not in block
assert "تصنيفاً فرعياً" not in block
assert "subcategories" not in block

# Generated page: 13 cards, each name + count, nothing else.
cards = re.findall(r'<div class="unit"><h3><a href="\.\./category/[^"]+/">.*?</div>', page)
assert len(cards) == 13, len(cards)
for card in cards:
    assert "بمصدر معلن" not in card, card
    assert "تصنيفاً فرعياً" not in card, card
    assert re.search(
        r"<p>(<b>\d+</b> نشاطاً|<b>\d+</b> أنشطة|نشاطان|نشاط واحد|لا أنشطة بعد)</p>",
        card), card
# Each card count matches the published records for its sector (derived,
# never hardcoded: counts grow with every approved activity).
records = json.loads(
    (ROOT / "data/businesses/records.json").read_text(encoding="utf-8"))["records"]
expected = collections.Counter(r["category_slug"] for r in records)
for card in cards:
    slug = re.search(r'href="\.\./category/([^"]+)/"', card).group(1)
    n = expected.get(slug, 0)
    shown = (f"<b>{n}</b> نشاطاً" if n > 10 else
             f"<b>{n}</b> أنشطة" if 3 <= n <= 10 else
             "نشاطان" if n == 2 else
             "نشاط واحد" if n == 1 else "لا أنشطة بعد")
    assert f"<p>{shown}</p>" in card, (slug, n, card)

print("test_categories_cards_simplify: OK")
