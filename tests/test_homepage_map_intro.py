from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
for f in ("scripts/build_site.py","index.html"):
    s=(ROOT/f).read_text(encoding="utf-8")
    assert "<h2>الخريطة التفاعلية</h2>" in s
    assert '<p class="sub">استكشف مواقع القرى والأنشطة على الخريطة.</p>' in s
    assert "قرية بإحداثيات من Wikidata (مصدر ثانوي معلن، تقريبية)" not in s
    assert "لا تُرسم حدود إدارية غير موثقة" not in s
    # Licence attribution under the map stays.
    assert "OpenStreetMap contributors" in s
print("ok")
