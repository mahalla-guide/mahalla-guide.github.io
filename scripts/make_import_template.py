"""Generate the admin Excel import template (admin/import-template.xlsx).

Custom template for «استيراد الأنشطة»: Arabic headers matching the
mandatory submission schema, an example row (to delete), instructions,
and sector/village reference sheets with data-validation dropdowns for
sector, area and phone-consent. Re-run after sector/village changes:

    python3 scripts/make_import_template.py
"""
import json
import os

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

HEADERS = ["اسم النشاط*", "القطاع*", "التخصص*", "المنطقة*", "العنوان بالتفصيل*",
           "وصف مختصر*", "رقم هاتف النشاط*", "موافقة نشر الهاتف*",
           "الموقع أو فيسبوك", "مواعيد العمل", "مصدر البيانات*", "ملاحظات"]
EXAMPLE = ["مثال — احذف هذا الصف: صيدلية النور", "الصحة والطب", "الصيدليات",
           "مدينة المحلة الكبرى", "شارع البحر، بجوار مستشفى المحلة العام",
           "صيدلية تخدم أهالي المنطقة وتوفر الأدوية ومستلزمات العناية اليومية.",
           "01000000000", "نعم", "https://www.facebook.com/example",
           "يومياً 9 صباحاً – 11 مساءً", "زيارة ميدانية 2026-12-25", ""]


def load(path):
    with open(os.path.join(ROOT, path), encoding="utf-8") as f:
        return json.load(f)["records"]


def main():
    cats = load("data/categories/categories.json")
    villages = load("data/geography/villages.json")
    wb = Workbook()

    ws = wb.active
    ws.title = "الأنشطة"
    ws.sheet_view.rightToLeft = True
    head_fill = PatternFill("solid", fgColor="104638")
    head_font = Font(bold=True, color="FFFFFF", size=12)
    for col, h in enumerate(HEADERS, 1):
        c = ws.cell(row=1, column=col, value=h)
        c.fill, c.font = head_fill, head_font
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    ws.row_dimensions[1].height = 34
    for col, v in enumerate(EXAMPLE, 1):
        c = ws.cell(row=2, column=col, value=v)
        c.font = Font(color="888888", italic=True)
        c.alignment = Alignment(wrap_text=True, vertical="center")
    ws.row_dimensions[2].height = 42
    widths = [30, 20, 20, 24, 34, 42, 18, 16, 32, 24, 26, 24]
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[chr(64 + i)].width = w
    ws.freeze_panes = "A2"
    # Keep phone as text so leading zeros survive.
    for r in range(2, 502):
        ws.cell(row=r, column=7).number_format = "@"

    areas = ["مدينة المحلة الكبرى"] + sorted(v["name_ar"] for v in villages)
    dv_sector = DataValidation(type="list", allow_blank=True,
                               formula1='"' + ",".join(c["name_ar"] for c in cats) + '"',
                               promptTitle="القطاع", prompt="اختر قطاعاً من القائمة")
    dv_area = DataValidation(type="list", allow_blank=True,
                             formula1='"' + ",".join(areas) + '"',
                             promptTitle="المنطقة", prompt="المدينة أو قرية محددة")
    dv_consent = DataValidation(type="list", allow_blank=True, formula1='"نعم,لا"',
                                promptTitle="موافقة نشر الهاتف", prompt="نعم أو لا")
    for dv, col in ((dv_sector, "B"), (dv_area, "D"), (dv_consent, "H")):
        ws.add_data_validation(dv)
        dv.add(f"{col}2:{col}501")

    ins = wb.create_sheet("تعليمات")
    ins.sheet_view.rightToLeft = True
    ins.column_dimensions["A"].width = 110
    lines = [
        "قالب استيراد الأنشطة — دليل المحلة الكبرى",
        "",
        "1) املأ ورقة «الأنشطة» فقط، صفاً لكل نشاط، واحذف صف المثال (الصف الثاني) قبل الرفع.",
        "2) الأعمدة المعلّمة بـ * إلزامية: الاسم، القطاع، التخصص، المنطقة، العنوان بالتفصيل،",
        "   وصف مختصر (20 حرفاً على الأقل)، رقم هاتف النشاط، موافقة نشر الهاتف (نعم/لا)، مصدر البيانات.",
        "3) القطاع والمنطقة وموافقة النشر: اختر من القوائم المنسدلة (أو اكتب الاسم كما في ورقتي",
        "   «القطاعات» و«القرى»؛ يقبل أيضاً رمز القطاع مثل trade-shopping ورمز القرية مثل v041).",
        "4) التخصص: من تخصصات القطاع في ورقة «القطاعات»، أو اكتب تخصصاً حراً وسيُسجَّل كما هو.",
        "5) المنطقة يجب أن تكون مدينة المحلة الكبرى أو قرية محددة — لا وحدة محلية وحدها.",
        "6) رقم الهاتف: اكتبه كاملاً بصفره الأول (مثال 01000000000). «نعم» تعني نشره على الموقع.",
        "7) مصدر البيانات إلزامي لكل صف (مثال: زيارة ميدانية، موقع النشاط الرسمي، قائمة رسمية).",
        "8) الحد الأقصى 500 صف في الملف الواحد. لا تكرر نشاطاً موجوداً في الدليل أو طلباً قائماً:",
        "   اللوحة ستعرض معاينة وتعلّم المكرر والخاطئ قبل أي إدخال، ولن تُدخل إلا الصفوف السليمة",
        "   التي تختارها، كطلبات «جديد» للمراجعة — لا نشر مباشر من الاستيراد.",
        "9) لا تغيّر أسماء الأعمدة في الصف الأول ولا ترتيبها.",
    ]
    for i, line in enumerate(lines, 1):
        c = ins.cell(row=i, column=1, value=line)
        c.alignment = Alignment(wrap_text=True)
        if i == 1:
            c.font = Font(bold=True, size=14, color="104638")

    sec = wb.create_sheet("القطاعات")
    sec.sheet_view.rightToLeft = True
    sec.column_dimensions["A"].width = 28
    sec.column_dimensions["B"].width = 24
    sec.column_dimensions["C"].width = 90
    sec.append(["القطاع", "الرمز", "التخصصات"])
    for c in cats:
        sec.append([c["name_ar"], c["slug"],
                    "، ".join(s["name_ar"] for s in c["subcategories"])])
    for row in sec.iter_rows(min_row=1, max_row=1):
        for c in row:
            c.fill, c.font = head_fill, head_font
    for row in sec.iter_rows(min_row=2):
        row[2].alignment = Alignment(wrap_text=True)

    vil = wb.create_sheet("القرى")
    vil.sheet_view.rightToLeft = True
    vil.column_dimensions["A"].width = 30
    vil.column_dimensions["B"].width = 12
    vil.column_dimensions["C"].width = 30
    vil.append(["المنطقة", "الرمز", "الوحدة المحلية"])
    vil.append(["مدينة المحلة الكبرى", "city-mahalla", "—"])
    for v in sorted(villages, key=lambda x: x["name_ar"]):
        vil.append([v["name_ar"], v["id"], v.get("local_unit") or ""])
    for row in vil.iter_rows(min_row=1, max_row=1):
        for c in row:
            c.fill, c.font = head_fill, head_font

    out = os.path.join(ROOT, "admin", "import-template.xlsx")
    wb.save(out)
    print("wrote", out, "| sectors", len(cats), "| villages", len(villages))


if __name__ == "__main__":
    main()
