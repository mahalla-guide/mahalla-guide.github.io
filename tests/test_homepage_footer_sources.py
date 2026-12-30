from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
for f in ("scripts/build_site.py","index.html"):
    s=(ROOT/f).read_text(encoding="utf-8")
    assert "<h3>المصادر</h3>" not in s
    assert "محافظة الغربية (gharbeia.gov.eg)" not in s
    assert "الوقائع المصرية — قرارات" not in s
    assert "<h3>الأقسام</h3>" in s
print("ok")
