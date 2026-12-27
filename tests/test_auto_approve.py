# -*- coding: utf-8 -*-
"""Offline tests: Yusuf 2026-12-27 auto-approve-mobile rule."""
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import auto_approve as aa
import source_proposals as sp

ANCHORS = [("مدينة المحلة الكبرى", 30.9685, 31.1636, "city", None),
           ("بلقينا", 30.9300, 31.1500, "village", "v016")]
SUB = {"pharmacies": "الصيدليات"}

def cand(element, name, phone, sector="health-medical", sub="pharmacies",
         lat=30.9700, lon=31.1650, address="شارع البحر"):
    return {"element": element, "name": name, "sector": sector, "sub": sub,
            "lat": lat, "lon": lon, "phone": phone, "address": address,
            "source_label": "مصدر اختبار"}

def main():
    # mobile detection: writings, landline/foreign/short rejected
    assert aa.egyptian_mobile("01001234567") == "01001234567"
    assert aa.egyptian_mobile("+20 111 222 3333") == "01112223333"
    assert aa.egyptian_mobile("0020 122 333 4444") == "01223334444"
    assert aa.egyptian_mobile("0401234567") is None       # landline
    assert aa.egyptian_mobile("+20 40 1234567") is None   # landline intl
    assert aa.egyptian_mobile("0100123") is None
    assert aa.egyptian_mobile(None) is None

    cands = [
        cand("e1", "صيدلية الجوال", "01001234567"),                    # auto
        cand("e2", "صيدلية الأرضي", "0401234567", lon=31.1700),        # stays new
        cand("e3", "صيدلية بلا هاتف", None, lon=31.1750),              # stays new
        # mobile but address names another village while area=city: bridge hold
        cand("e4", "صيدلية التعارض", "01112223333", lon=31.1800,
             address="قرية بلقينا بجوار المدرسة"),
        # mobile but unknown sector: bridge hold
        cand("e5", "نشاط مجهول", "01223334444", sector="nope", sub=None,
             lon=31.1850),
    ]
    report, proposals = sp.classify(cands, "daily_overture", [], [], [],
                                    ANCHORS, 20, "2026-12-27", SUB)
    by_el = {p["payload"]["معرف عنصر المصدر"]: p for p in proposals}
    assert by_el["e1"]["status"] == "معتمد للنشر", by_el["e1"]
    assert by_el["e1"]["reviewer_note"] == aa.RULE_NOTE
    assert "حالة الاعتماد" in by_el["e1"]["payload"]
    assert by_el["e2"]["status"] == "جديد" and by_el["e3"]["status"] == "جديد"
    assert by_el["e4"]["status"] == "جديد" and by_el["e5"]["status"] == "جديد"
    assert [e["name"] for e in report["auto_approved"]] == ["صيدلية الجوال"]
    held = {e["name"]: e["reason"] for e in report["auto_approve_held"]}
    assert set(held) == {"صيدلية التعارض", "نشاط مجهول"}, held
    summary = sp.markdown_summary(report, "اختبار")
    assert "تقرير الاعتماد التلقائي" in summary and "صيدلية الجوال" in summary
    assert "صيدلية التعارض" in summary

    # duplicate vs directory never reaches auto-approval (classify dedupe)
    records = [{"id": "b1", "name_ar": "محل قائم", "contact": {"phone": "01009998888"},
                "location": {"coordinates": {"lat": 30.97, "lon": 31.165}}}]
    report2, props2 = sp.classify(
        [cand("e6", "محل آخر", "+20 100 999 8888")], "daily_overture",
        records, [], [], ANCHORS, 20, "2026-12-27", SUB)
    assert props2 == [] and report2["auto_approved"] == []
    assert report2["duplicates"][0]["reason"] == "duplicate_phone"
    print("auto-approve tests OK")

if __name__ == "__main__":
    main()
