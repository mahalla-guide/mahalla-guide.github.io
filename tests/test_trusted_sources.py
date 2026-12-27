# -*- coding: utf-8 -*-
"""Offline tests: Overture + Wikidata proposal pipeline (no network)."""
import importlib.util, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import overture_update as ov
import source_proposals as sp
import wikidata_update as wd

ANCHORS = [("مدينة المحلة الكبرى", 30.9685, 31.1636, "city", None),
           ("بلقينا", 30.9300, 31.1500, "village", "v016")]
SUB = {"pharmacies": "الصيدليات", "worship": "دور العبادة"}

ROWS = [
 {"id": "ov-new", "name": "صيدلية الشفاء", "basic_category": "pharmacy_and_drug_store",
  "lat": 30.9700, "lon": 31.1650, "phones": ["+20 100 123 4567"],
  "websites": [], "socials": [], "addresses": [{"freeform": "شارع البحر", "locality": "المحلة الكبرى قسم 1"}]},
 {"id": "ov-known", "name": "مطعم الأصيل", "basic_category": "restaurant",
  "lat": 30.9690, "lon": 31.1640, "phones": [], "addresses": [{"locality": "المحلة الكبرى قسم 1"}]},
 {"id": "ov-other", "name": "محل سمنود", "basic_category": "shopping",
  "lat": 30.9700, "lon": 31.1650, "phones": [], "addresses": [{"locality": "مركز سمنود"}]},
 {"id": "ov-unmapped", "name": "نهر", "basic_category": "river",
  "lat": 30.9700, "lon": 31.1650, "phones": [], "addresses": []},
 {"id": "ov-dupname", "name": "سوبر ماركت المدينة", "basic_category": "shopping",
  "lat": 30.9720, "lon": 31.1670, "phones": [], "addresses": [{"locality": "المحلة الكبرى قسم 2"}]},
]
RECORDS = [
 {"id": "b1", "name_ar": "مطعم الأصيل", "overture_id": "ov-known",
  "contact": {"phone": None}, "location": {"coordinates": {"lat": 30.969, "lon": 31.164}}},
 {"id": "b2", "name_ar": "سوبر ماركت المدينة", "contact": {"phone": "01009998888"},
  "location": {"coordinates": {"lat": 30.972, "lon": 31.167}}},
]

def main():
    cands, skipped = ov.rows_to_candidates(ROWS, ANCHORS, "2026-12-16.0")
    assert skipped["other_markaz"] == 1 and skipped["unmapped"] == 1, skipped
    assert len(cands) == 3, cands
    report, proposals = sp.classify(cands, ov.SOURCE, RECORDS, [], [], ANCHORS, 20, "2026-12-27", SUB)
    assert report["already_in_directory"] == 1, report
    assert report["new_candidates"] == 1, report  # dup name blocked
    assert report["duplicates"][0]["reason"] == "duplicate_name"
    p = proposals[0]["payload"]
    # mobile-carrying + conflict-free -> auto-approved (Yusuf 2026-12-27)
    assert proposals[0]["source"] == "daily_overture" and proposals[0]["status"] == "معتمد للنشر"
    assert [e["name"] for e in report["auto_approved"]] == ["صيدلية الشفاء"]
    assert p["موافقة نشر رقم الهاتف"] == "نعم" and p["رقم هاتف النشاط"]
    assert p["معرف عنصر المصدر"] == "ov-new" and "بانتظار المراجعة" not in p["وصف مختصر للنشاط"]
    # cap
    many = [dict(cands[0], element=f"ov-{i}", name=f"نشاط {i}", phone=None,
                 lat=30.97, lon=31.165 + (i % 5) * 0.002) for i in range(25)]
    report2, props2 = sp.classify(many, ov.SOURCE, [], [], [], ANCHORS, 20, "2026-12-27", SUB)
    assert len(props2) == 20 and report2["remainder_over_cap"] == 5, report2
    # wikidata parse + scope
    bindings = [
      {"item": {"value": "http://www.wikidata.org/entity/Q1"},
       "itemLabel": {"value": "مسجد النور"}, "coord": {"value": "Point(31.165 30.97)"},
       "type": {"value": "http://www.wikidata.org/entity/Q32815"}},
      {"item": {"value": "http://www.wikidata.org/entity/Q2"},
       "itemLabel": {"value": "مسجد طنطا"}, "coord": {"value": "Point(31.0 30.79)"},
       "type": {"value": "http://www.wikidata.org/entity/Q32815"}},
    ]
    wc = wd.parse_bindings(bindings)
    assert len(wc) == 2 and wc[0]["sector"] == "public-services"
    report3, props3 = sp.classify(wc, wd.SOURCE, [], [], [], ANCHORS, 20, "2026-12-27", SUB)
    assert report3["out_of_scope"] == 1 and len(props3) == 1, report3
    assert props3[0]["payload"]["موافقة نشر رقم الهاتف"] == "لا"  # no phone published
    print("trusted sources tests OK")

if __name__ == "__main__":
    main()
