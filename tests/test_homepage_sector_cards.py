# -*- coding: utf-8 -*-
"""Homepage sector cards: name + activity count only."""
import pathlib, re

ROOT = pathlib.Path(__file__).resolve().parent.parent
build = (ROOT / "scripts/build_site.py").read_text(encoding="utf-8")
index = (ROOT / "index.html").read_text(encoding="utf-8")

# Generator: cards carry only the activity count.
assert "_activity_count" in build
card_block = build.split("cat_cells =", 1)[1].split("sector_note", 1)[0]
assert "سجل موثق ومراجع" not in card_block
assert "تصنيفاً فرعياً" not in card_block
assert "subcategories" not in card_block

# Generated homepage: 13 cards, each name + count, nothing else.
sectors = index.split('class="sectors">', 1)[1].split("</div></section>", 1)[0] \
    if 'class="sectors">' in index else ""
cards = re.findall(r'<a class="cell" href="category/[^"]+/".*?</a>', sectors)
assert len(cards) == 13, len(cards)
for card in cards:
    assert "موثق ومراجع" not in card, card
    assert "تصنيفاً فرعياً" not in card, card
    assert re.search(r"<span>(\d+ نشاطاً|\d+ أنشطة|نشاطان|نشاط واحد|لا أنشطة بعد)</span>", card), card
assert "52 نشاطاً" in index  # مصانع المحلة الكبرى

print("test_homepage_sector_cards: OK")
