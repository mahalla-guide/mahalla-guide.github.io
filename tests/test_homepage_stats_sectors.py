# -*- coding: utf-8 -*-
"""Homepage stats/sectors simplified 2026-12-30: clean counts only,
no source names or verification/coordinate detail in the stats strip
or the sectors intro. Attribution elsewhere (map/footer) untouched."""
import os, re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BANNED_STATS = ("مؤكدة رسمياً", "من أصل 352", "بإحداثيات موسومة المصدر")
BANNED_SECTOR = ("مصادر مفتوحة معلنة", "OpenStreetMap وOverture Maps",
                 "القطاعات الفارغة تنتظر")


def _section(text, start, end):
    i = text.index(start)
    return text[i:text.index(end, i)]


def test_homepage_stats_sectors():
    gen = open(os.path.join(ROOT, "scripts/build_site.py"), encoding="utf-8").read()
    page = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
    for text in (gen, page):
        stats = _section(text, '<section class="stats">', "</section>")
        for bad in BANNED_STATS:
            assert bad not in stats, bad
        assert stats.count('class="stat"') == 4
    note = gen[gen.index("sector_note ="):gen.index("# ---- share section")]
    for bad in BANNED_SECTOR:
        assert bad not in note, bad
    assert "سجل نشاط موثق ومراجع في" in note
    assert re.search(r"\d+ سجل نشاط موثق ومراجع في \d+ قطاعاً\.", page)


if __name__ == "__main__":
    test_homepage_stats_sectors()
    print("ok")
