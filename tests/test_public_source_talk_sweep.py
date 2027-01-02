# -*- coding: utf-8 -*-
"""Public pages carry no source talk (Yusuf: source is admin-only).

Generators and generated samples: activity footer, /categories/ meta,
/add/, local-unit pages, /hamlets/, /browse/. The homepage trusted-source
auto-publish line is Yusuf's own rule and stays; stored descriptions and
records.json are untouched by this sweep.
"""
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent

BANNED = ("بيانات بمصادر معلنة", "بمصدره المعلن", "مصادر مفتوحة معلنة",
          "مصدر مفتوح", "منشور بمصدر معلن", "سجل نشاط بمصادر معلنة")

for rel in ("scripts/build_directory.py", "scripts/build_add.py",
            "scripts/build_pages.py"):
    src = (ROOT / rel).read_text(encoding="utf-8")
    for txt in BANNED:
        assert txt not in src, (rel, txt)

pages = (ROOT / "scripts/build_pages.py").read_text(encoding="utf-8")
assert '("المصادر"' not in pages
assert "قرارات رسمية" not in pages and "القرارين الرسميين" not in pages
assert "source_documents" not in pages.split("# ---------- /hamlets/ ----------")[1].split("write_sitemap")[0]

samples = {
    "categories/index.html": "بيانات موثقة ومراجعة من إدارة الدليل",
    "add/index.html": "يظهر للزائر ما تم اعتماده فقط",
    "hamlets/index.html": "عزب مركز المحلة الكبرى",
    "browse/index.html": "سجلات الأنشطة المنشورة في الدليل",
    "local-unit/u001/index.html": "عدد القرى المسماة",
}
for rel, needle in samples.items():
    page = (ROOT / rel).read_text(encoding="utf-8")
    for txt in BANNED:
        assert txt not in page, (rel, txt)
    assert needle in page, rel

hamlets = (ROOT / "hamlets/index.html").read_text(encoding="utf-8")
assert "قرارات رسمية" not in hamlets and "<b>القرار</b>" not in hamlets
unit = (ROOT / "local-unit/u001/index.html").read_text(encoding="utf-8")
assert "<td>المصادر</td>" not in unit

# One generated activity page: footer wording, neighbours intact.
biz = sorted((ROOT / "business").glob("b*/index.html"))[0]
page = biz.read_text(encoding="utf-8")
assert "بيانات موثقة ومراجعة من إدارة الدليل" in page
assert "بيانات بمصادر معلنة" not in page

print("test_public_source_talk_sweep: OK")
