# -*- coding: utf-8 -*-
"""Offline test: data source is admin-only on activity pages (2026-12-30).

Public pages must not render «مصدر البيانات: …» or source sentences inside
descriptions, while the rest of the admin-approved description stays, and
the admin list shows the source. Future proposals must not put the source
name in the public description either (it stays in admin payload fields).

Run: python3 tests/test_activity_source_admin_only.py
Builds into a temp SITE_ROOT with a tiny fixture; no network, no repo writes.
"""
import json, os, shutil, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def rec(bid, description, source_name=None):
    r = {"id": bid, "slug": bid, "name_ar": "نشاط " + bid, "name_en": None,
         "category_slug": "trade-shopping", "subcategory_slug": None,
         "specialty": "تخصص تجريبي", "description": description,
         "working_hours": None, "services": [],
         "location": {"area_type": "city", "village_id": None,
                      "district_id": None, "coordinates": None,
                      "address_text": "شارع تجريبي 1"},
         "contact": {"phone": "01012345678", "whatsapp": None,
                     "website": None, "facebook": None},
         "verification_status": "PUBLISHED"}
    if source_name:
        r["source_name"] = source_name
    return r


def main():
    tmp = tempfile.mkdtemp(prefix="daleel-source-")
    try:
        for d in ("data/businesses", "data/categories", "data/geography"):
            os.makedirs(os.path.join(tmp, d))
        records = [
            # auto description only: source segment used to be appended
            rec("b00001", None, "Overture Maps (مصدرها الأساسي Meta)"),
            # real description + Deltawy source sentence: keep the real part
            rec("b00002",
                "عيادة تجريبية — العيادات في مدينة المحلة الكبرى، العنوان: الشون. "
                "بيانات منشورة في مصدر دلتاوي وتحتاج تأكيداً عند المراجعة."),
            # description is only a source sentence: fall back to auto text
            rec("b00003", "نشاط مسجل في Overture Maps (إصدار 2026-12-16.0)."),
            rec("b00004", "مسجد مسجل في ويكي بيانات (Wikidata)."),
            rec("b00005",
                "نشاط مسجل في OpenStreetMap — مقترح تحديث يومي بانتظار المراجعة. "
                "المصدر: https://www.openstreetmap.org/node/1"),
        ]
        json.dump({"records": records},
                  open(os.path.join(tmp, "data/businesses/records.json"), "w",
                       encoding="utf-8"), ensure_ascii=False)
        for rel in ("data/categories/categories.json",
                    "data/geography/villages.json"):
            shutil.copy(os.path.join(ROOT, rel), os.path.join(tmp, rel))
        env = dict(os.environ, SITE_ROOT=tmp)
        out = subprocess.run(
            [sys.executable, os.path.join(ROOT, "scripts/build_directory.py")],
            env=env, capture_output=True, text=True)
        assert out.returncode == 0, out.stderr

        banned = ("مصدر البيانات", "Overture", "دلتاوي", "Wikidata",
                  "ويكي بيانات", "OpenStreetMap", "مسجل في",
                  "بيانات بمصدر معلن", "يعرض مصدره", "موسوم بمصدره")
        for bid in ("b00001", "b00002", "b00003", "b00004", "b00005"):
            page = open(os.path.join(tmp, f"business/{bid}/index.html"),
                        encoding="utf-8").read()
            for txt in banned:
                assert txt not in page, (bid, txt)
            assert "شارع تجريبي 1" in page, bid  # neighbours intact
        page2 = open(os.path.join(tmp, "business/b00002/index.html"),
                     encoding="utf-8").read()
        assert "عيادة تجريبية" in page2 and "نبذة عن النشاط" in page2
        page3 = open(os.path.join(tmp, "business/b00003/index.html"),
                     encoding="utf-8").read()
        assert "نبذة عن النشاط" not in page3  # nothing left but the source
        assert "نشاط b00003" in page3
        # No auto intro paragraph: auto text lives only in <head> meta,
        # never as a visible <p> under the <h1> (Yusuf, 2026-12-30).
        for bid in ("b00001", "b00003", "b00004", "b00005"):
            page = open(os.path.join(tmp, f"business/{bid}/index.html"),
                        encoding="utf-8").read()
            body = page.split("</head>", 1)[1]
            assert "رقم الهاتف منشور في الصفحة" not in body, bid
            assert "مركز المحلة الكبرى، محافظة الغربية" not in body, bid
            assert 'name="description"' in page, bid  # SEO meta kept
        # Admin-approved description still visible exactly once (نبذة),
        # not duplicated as an intro under the title.
        assert page2.split("</head>", 1)[1].count("عيادة تجريبية") == 1

        cats = open(os.path.join(tmp, "categories/index.html"),
                    encoding="utf-8").read()
        assert "موسوم بمصدره" not in cats and "OpenStreetMap" not in cats

        # Admin list shows the source (admin-only), public generator does not
        admin_js = open(os.path.join(ROOT, "admin/admin.js"),
                        encoding="utf-8").read()
        assert "المصدر: " in admin_js and "r.source_name" in admin_js

        # Future proposals: public description must not name the source,
        # while the admin payload keeps the «مصدر البيانات» field.
        for rel in ("scripts/source_proposals.py",
                    "scripts/daily_source_update.py",
                    "scripts/overture_update.py",
                    "scripts/wikidata_update.py"):
            src = open(os.path.join(ROOT, rel), encoding="utf-8").read()
            assert "مسجل في" not in src, rel
        proposals = open(os.path.join(ROOT, "scripts/source_proposals.py"),
                         encoding="utf-8").read()
        assert '"مصدر البيانات": c["source_label"]' in proposals
        print("OK test_activity_source_admin_only")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
