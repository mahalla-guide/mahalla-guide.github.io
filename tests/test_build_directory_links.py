# -*- coding: utf-8 -*-
"""Offline test: business pages render website/facebook/whatsapp contact links.

Run: python3 tests/test_build_directory_links.py
Builds into a temp SITE_ROOT with a tiny fixture; no network, no repo writes.
"""
import json, os, shutil, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def rec(bid, contact):
    return {"id": bid, "slug": bid, "name_ar": "نشاط " + bid, "name_en": None,
            "category_slug": "trade-shopping", "subcategory_slug": None,
            "location": {"area_type": "city", "village_id": None,
                         "district_id": None, "coordinates": None},
            "contact": contact, "verification_status": "PUBLISHED"}


def main():
    tmp = tempfile.mkdtemp(prefix="daleel-links-")
    try:
        os.makedirs(os.path.join(tmp, "data/businesses"))
        os.makedirs(os.path.join(tmp, "data/categories"))
        os.makedirs(os.path.join(tmp, "data/geography"))
        records = [
            rec("b90002", {"phone": None, "whatsapp": "01012345678",
                           "website": "https://example.com/shop?a=1&b=2",
                           "facebook": "https://www.facebook.com/share/1Cyz1Pkg9c/"}),
            rec("b00001", {"phone": "01000000000", "whatsapp": None,
                           "website": "javascript:alert(1)",
                           "facebook": "notaurl"}),
        ]
        json.dump({"records": records},
                  open(os.path.join(tmp, "data/businesses/records.json"), "w", encoding="utf-8"),
                  ensure_ascii=False)
        for src, dst in [("data/categories/categories.json", "data/categories/categories.json"),
                         ("data/geography/villages.json", "data/geography/villages.json")]:
            shutil.copy(os.path.join(ROOT, src), os.path.join(tmp, dst))
        env = dict(os.environ, SITE_ROOT=tmp)
        out = subprocess.run([sys.executable, os.path.join(ROOT, "scripts/build_directory.py")],
                             env=env, capture_output=True, text=True)
        assert out.returncode == 0, out.stderr

        page = open(os.path.join(tmp, "business/b90002/index.html"), encoding="utf-8").read()
        assert "صفحة فيسبوك" in page and "زيارة صفحة فيسبوك" in page
        assert 'href="https://www.facebook.com/share/1Cyz1Pkg9c/"' in page
        assert "الموقع الإلكتروني" in page
        assert 'href="https://example.com/shop?a=1&amp;b=2"' in page
        assert "واتساب" in page and 'href="https://wa.me/201012345678"' in page
        assert '"sameAs"' in page and "facebook.com/share/1Cyz1Pkg9c" in page
        assert 'target="_blank" rel="noopener noreferrer"' in page

        bad = open(os.path.join(tmp, "business/b00001/index.html"), encoding="utf-8").read()
        assert "javascript:" not in bad and "notaurl" not in bad
        assert "صفحة فيسبوك" not in bad and "الموقع الإلكتروني" not in bad
        print("OK test_build_directory_links")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
