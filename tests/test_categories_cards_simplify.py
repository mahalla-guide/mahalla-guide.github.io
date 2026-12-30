# -*- coding: utf-8 -*-
"""Categories page cards: name + activity count only, like the homepage."""
import pathlib, re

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
assert "<b>63</b> نشاطاً" in page  # السيارات والمواصلات

print("test_categories_cards_simplify: OK")
