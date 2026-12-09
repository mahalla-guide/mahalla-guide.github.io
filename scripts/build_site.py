# -*- coding: utf-8 -*-
"""Build index.html + search index + sitemap/robots/manifest from data/*.json.
Counts are computed from the data at build time (Daleel reference convention).
Sections with no verified data are omitted, never faked.
"""
import json, os, html, unicodedata, datetime

ROOT = os.environ.get("SITE_ROOT", "/downloads/mahalla-static")
BASE_URL = "https://mahalla-guide.github.io"
TODAY = "2026-12-09"

def load(p):
    return json.load(open(os.path.join(ROOT, p), encoding="utf-8"))["records"]

units = load("data/geography/local-units.json")
villages = load("data/geography/villages.json")
hamlets = load("data/geography/hamlets.json")
neighborhoods = load("data/geography/neighborhoods.json")
categories = load("data/categories/categories.json")
SECTORNAMES = {c["slug"]: c["name_ar"] for c in categories}
city = load("data/geography/city.json")[0]
center = load("data/geography/center.json")[0]

e = html.escape
def norm(s):
    s = unicodedata.normalize("NFKD", s or "")
    s = "".join(c for c in s if not unicodedata.combining(c))
    for a, b in [("أ", "ا"), ("إ", "ا"), ("آ", "ا"), ("ى", "ي"), ("ة", "ه")]:
        s = s.replace(a, b)
    return s.replace(" ", "")

n_coords = sum(1 for v in villages if v.get("coordinates"))
n_verified = sum(1 for v in villages if v["verification_status"] == "verified_official")

# ---- search index (geography + categories; businesses land in later phases) ----
idx = []
VID = {v["name_ar"]: v["id"] for v in villages}
for u in units:
    idx.append({"name": u["name_ar"], "norm": norm(u["name_ar"]), "type": "unit",
                "parent": None, "status": u["verification_status"], "href": "local-unit/" + u["id"] + "/"})
for v in villages:
    idx.append({"name": v["name_ar"], "norm": norm(v["name_ar"]), "type": "village",
                "parent": v.get("local_unit"), "status": v["verification_status"], "href": "village/" + v["id"] + "/"})
for h in hamlets:
    href = "village/" + VID[h["parent_village"]] + "/" if h.get("parent_village") in VID else "hamlets/"
    idx.append({"name": h["name_ar"], "norm": norm(h["name_ar"]), "type": "hamlet",
                "parent": h.get("parent_village") or h.get("local_unit"), "status": h["verification_status"], "href": href})
for c in categories:
    idx.append({"name": c["name_ar"], "norm": norm(c["name_ar"]), "type": "category", "parent": None, "status": None, "href": "category/" + c["slug"] + "/"})
    for s in c["subcategories"]:
        idx.append({"name": s["name_ar"], "norm": norm(s["name_ar"]), "type": "subcategory",
                    "parent": c["name_ar"], "status": None, "href": "category/" + c["slug"] + "/"})
biz_path = os.path.join(ROOT, "data", "businesses", "records.json")
biz = []
if os.path.exists(biz_path):
    biz = json.load(open(biz_path, encoding="utf-8"))["records"]
    for r in biz:
        idx.append({"name": r["name_ar"], "norm": norm(r["name_ar"]), "type": "business",
                    "parent": SECTORNAMES.get(r["category_slug"], r["category_slug"]), "status": r["verification_status"],
                    "href": "business/" + r["id"] + "/"})
json.dump({"metadata": {"generated_at": TODAY, "record_count": len(idx)}, "records": idx},
          open(os.path.join(ROOT, "data", "search-index.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)

# ---- villages grouped by unit ----
by_unit = {}
unassigned = []
for v in villages:
    (by_unit.setdefault(v["local_unit"], []) if v["local_unit"] else unassigned).append(v)
BADGE = {"verified_official": '<span class="badge v">مؤكد رسمياً</span>',
         "reported_secondary": '<span class="badge s">بيانات ثانوية</span>'}
def vli(v):
    main = ' <span class="cnt">(مقر الوحدة)</span>' if v["type"] == "main_village" else ""
    return '<li><a href="village/' + v["id"] + '/">' + e(v["name_ar"]) + "</a>" + main + BADGE.get(v["verification_status"], "") + "</li>"
unit_cards = []
for u in sorted(units, key=lambda x: x["id"]):
    vs = sorted(by_unit.get(u["name_ar"], []), key=lambda r: (r["type"] != "main_village", r["name_ar"]))
    unit_cards.append(
        '<div class="unit" id="u' + u["id"] + '"><h3>' + e(u["name_ar"]) + BADGE.get(u["verification_status"], "") +
        ' <span class="cnt">' + str(len(vs)) + ' قرية مسماة</span></h3><ul>' +
        "".join(vli(v) for v in vs) + "</ul></div>")
if unassigned:
    unit_cards.append('<div class="unit"><h3>قرى رسمية بلا إسناد لوحدة <span class="cnt">'
                      + str(len(unassigned)) + '</span></h3><ul>' + "".join(vli(v) for v in unassigned) + "</ul></div>")

# ---- map markers (verified-source coords only) ----
markers = [{"name": v["name_ar"], "lat": v["coordinates"]["lat"], "lon": v["coordinates"]["lon"],
            "unit": v.get("local_unit"), "status": v["verification_status"],
            "precision": v["coordinates"].get("precision", "")}
           for v in villages if v.get("coordinates")]
markers_js = json.dumps(markers, ensure_ascii=False)

# ---- categories grid (linked to real /category/ pages, counts from data) ----
biz_counts = {}
for r in biz:
    biz_counts[r["category_slug"]] = biz_counts.get(r["category_slug"], 0) + 1
cat_cells = "".join(
    '<a class="cell" href="category/' + c["slug"] + '/"><span class="ic" aria-hidden="true">◈</span><div><b>' + e(c["name_ar"]) +
    '</b><span>' + (str(biz_counts[c["slug"]]) + ' سجل بمصدر معلن · ' if biz_counts.get(c["slug"]) else 'لا سجلات موثقة بعد · ') +
    str(len(c["subcategories"])) + ' تصنيفاً فرعياً</span></div></a>'
    for c in categories)

sector_note = (f'{len(biz)} سجل أنشطة من مصادر مفتوحة معلنة (OpenStreetMap) في ' +
               str(sum(1 for c in categories if biz_counts.get(c["slug"]))) +
               ' قطاعات من 12؛ القطاعات الفارغة تنتظر سجلات موثقة فقط.')

ld = {
    "@context": "https://schema.org", "@type": "WebSite",
    "name": "دليل المحلة الكبرى", "inLanguage": "ar",
    "about": {"@type": "City", "name": "المحلة الكبرى",
              "containedInPlace": {"@type": "AdministrativeArea", "name": "محافظة الغربية، مصر"}},
}

page = f"""<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>دليل المحلة الكبرى | المدينة والقرى والخدمات في مكان واحد</title>
<meta name="description" content="دليل المحلة الكبرى: الوحدات المحلية والقرى والعزب والخدمات والأنشطة المحلية، ببيانات موثقة المصادر وحالات تحقق معلنة.">
<meta property="og:type" content="website">
<meta property="og:title" content="دليل المحلة الكبرى">
<meta property="og:description" content="المدينة والقرى والخدمات في مكان واحد — بيانات موثقة المصادر.">
<meta property="og:locale" content="ar_AR">
<link rel="canonical" href="{BASE_URL}/">
<meta property="og:url" content="{BASE_URL}/">
<meta property="og:image" content="{BASE_URL}/assets/images/og-ar.png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta name="theme-color" content="#123f34">
<link rel="manifest" href="manifest.json">
<link rel="stylesheet" href="assets/css/style.css">
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" integrity="sha256-p4NxAoJBhIIN+hmNHrzRCf9tD/miZyoHS5obTRR9BMY=" crossorigin="">
<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>
</head>
<body>
<a class="skip" href="#main">تخطَّ إلى المحتوى</a>
<header class="hdr"><div class="wrap">
<a class="logo" href="./"><svg viewBox="0 0 34 34" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><rect x="4" y="4" width="26" height="26" rx="3"/><path d="M4 13h26M4 22h26M13 4v26M22 4v26"/></svg><span>دليل المحلة الكبرى<small>MAHALLA EL-KUBRA GUIDE</small></span></a>
<nav class="nav" aria-label="القائمة الرئيسية">
<a href="./" aria-current="page">الرئيسية</a>
<a href="#units">الوحدات والقرى</a>
<a href="#categories">القطاعات</a>
<a href="map/">الخريطة</a>
<a href="browse/">تصفح وفلترة</a>
<a href="add/">أضف نشاطك</a>
<a href="categories/">الأنشطة</a>
<a href="#about">عن الدليل</a>
</nav>
<div class="tools"><button class="btn" data-theme-toggle aria-pressed="false">الوضع الليلي</button></div>
</div></header>

<main id="main">
<section class="hero"><div class="wrap">
<h1>دليل المحلة الكبرى</h1>
<p>المدينة والقرى والعزب والخدمات والأنشطة المحلية في مكان واحد — كل سجل بمصدر معلن وحالة تحقق واضحة.</p>
<form class="sbox" role="search" onsubmit="return false">
<div class="fld" data-search><label for="q">ابحث في مدينة المحلة الكبرى وقراها</label><input id="q" type="search" autocomplete="off" aria-describedby="q-help" placeholder="اسم قرية أو وحدة محلية أو نشاط، مثل: بشبيش أو صيدلية"><div class="sug" hidden></div></div>
<div><label for="sel-unit">الوحدة المحلية</label><select id="sel-unit" data-combobox onchange="var t=document.getElementById(this.value);if(t)t.scrollIntoView({{behavior:'smooth'}})"><option value="">اختر الوحدة…</option>{"".join(f'<option value="u{u["id"]}">{e(u["name_ar"])}</option>' for u in sorted(units, key=lambda x: x["id"]))}</select></div>
<button class="btn pri" type="submit">بحث</button>
</form>
<p class="hint" id="q-help">يشمل البحث الوحدات المحلية والقرى والعزب في مركز المحلة الكبرى، والأنشطة والقطاعات المسجلة في المدينة والقرى.</p>
</div></section>

<section class="stats"><div class="wrap">
<div class="stat"><b>{len(units)}</b><span>وحدة محلية</span></div>
<div class="stat"><b>{len(villages)}</b><span>قرية مسماة ({n_verified} مؤكدة رسمياً)</span></div>
<div class="stat"><b>{len(hamlets)}</b><span>عزبة مؤكدة رسمياً (من أصل 352)</span></div>
<div class="stat"><b>{n_coords}</b><span>قرية بإحداثيات موسومة المصدر</span></div>
<div class="src">الأعداد محسوبة من بيانات الدليل الفعلية عند البناء — {TODAY}</div>
</div></section>

<section class="sec" id="categories"><div class="wrap">
<div class="sechead"><h2>القطاعات الرئيسية</h2></div>
<p class="sub">{sector_note}</p>
<div class="sectors">{cat_cells}</div>
</div></section>

<section class="sec" id="city"><div class="wrap">
<h2>دليل مدينة المحلة الكبرى</h2>
<p class="sub">عاصمة الغزل والنسيج في مصر — مركز محافظة الغربية.</p>
<ul class="prose">
<li>حيّان: حي أول وحي ثانٍ <span class="badge s">أسماء من مصدر ثانوي (Wikidata)</span> — العدد مؤكد من صفحة محافظة الغربية.</li>
<li>11 شياخة حسب الصفحة الرسمية؛ أسماؤها غير متوفرة من مصدر رسمي بعد.</li>
<li>الإحداثيات التقريبية للمدينة من Wikidata (Q312723) موسومة كمصدر ثانوي معلن.</li>
</ul>
</div></section>

<section class="sec" id="units"><div class="wrap">
<h2>الوحدات المحلية والقرى</h2>
<p class="sub">{len(units)} وحدة محلية، {len(villages)} قرية مسماة. كل اسم موسوم بحالة تحققه؛ التفاصيل والمصادر في صفحات القرى (مرحلة 9).</p>
<div class="units">{"".join(unit_cards)}</div>
</div></section>

<section class="sec" id="map-sec"><div class="wrap">
<h2>الخريطة التفاعلية</h2>
<p class="sub">{n_coords} قرية بإحداثيات من Wikidata (مصدر ثانوي معلن، تقريبية). لا تُرسم حدود إدارية غير موثقة.</p>
<div id="map" role="application" aria-label="خريطة قرى مركز المحلة الكبرى"></div>
<p class="mapnote">الخلفية: OpenStreetMap contributors — الإحداثيات: Wikidata (CC0) بمطابقة موثقة. مواقع تقريبية لمراكز القرى وليست حدوداً.</p>
</div></section>

<section class="sec" id="contribute"><div class="wrap prose">
<h2>أضف نشاطك التجاري</h2>
<p>سيفتح الدليل باب مساهمات السكان: إضافة نشاط، اقتراح قرية أو عزبة، تصحيح رقم أو عنوان، الإبلاغ عن نشاط مغلق.</p>
<p><a class="btn pri" href="add/">أضف نشاطك الآن</a></p>
<p><b>قاعدة ثابتة:</b> كل مساهمة تمر بمراجعة قبل النشر، ولا يُنشر أي إدخال تلقائياً، مع توثيق مصدر المعلومة ووقت تقديمها.</p>
</div></section>

<section class="sec" id="about"><div class="wrap prose">
<h2>عن الدليل</h2>
<ul>
<li>كل سجل من مصدر معلن مع رابط للسجل الأصلي، وتظهر حالة التحقق على كل اسم.</li>
<li>لا نكتب بيانات اتصال أو عناوين من عندنا، ولا نعرض تقييمات أو مراجعات.</li>
<li>الحقول غير المتوفرة تُخفى ولا تُملأ بقيم افتراضية.</li>
<li>الأولوية للمصادر الرسمية (محافظة الغربية، القرارات المنشورة في الوقائع المصرية)، ثم المصادر المفتوحة المعلنة (Wikidata ترخيص CC0).</li>
</ul>
<p>حدود الدليل حالياً: تغطية العزب {len(hamlets)} من 352 رسمياً، وأسماء الشياخات غير متوفرة، وصفحات الأنشطة لم تُفتح بعد. التفاصيل الكاملة في تقرير اكتمال التغطية الجغرافية.</p>
</div></section>
</main>

<footer class="ftr"><div class="wrap">
<div class="grid">
<div><h3>دليل المحلة الكبرى</h3><p>مرجع رقمي محلي للمدينة والقرى: خدمات وأنشطة ومعلومات محلية موثقة المصادر، بلا تقييمات ولا مراجعات.</p></div>
<div><h3>الأقسام</h3><ul><li><a href="#units">الوحدات والقرى</a></li><li><a href="#categories">القطاعات</a></li><li><a href="map/">الخريطة</a>
<a href="browse/">تصفح وفلترة</a>
<a href="add/">أضف نشاطك</a></li></ul></div>
<div><h3>المصادر</h3><ul><li>محافظة الغربية (gharbeia.gov.eg)</li><li>الوقائع المصرية — قرارات 959/2024 و214/2025 و546/2025</li><li>Wikidata (CC0)</li></ul></div>
</div>
<div class="base"><span>© 2026 دليل المحلة الكبرى</span><span>نسخة محلية قيد البناء — غير منشورة</span></div>
</div></footer>

<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js" integrity="sha256-20nQCchB9co0qIjJZRGuk2/Z9VM+kNiyxNV1lvTlZBo=" crossorigin="" defer></script>
<script src="assets/js/main.js" defer></script>
<script src="assets/js/combobox.js" defer></script>
<script src="assets/js/search.js" defer></script>
<script>
window.addEventListener("load", function () {{
  if (!window.L) return;
  var markers = {markers_js};
  var map = L.map("map").setView([{city["coordinates"]["lat"]}, {city["coordinates"]["lon"]}], 11);
  L.tileLayer("https://tile.openstreetmap.org/{{z}}/{{x}}/{{y}}.png", {{
    attribution: "&copy; OpenStreetMap contributors", maxZoom: 18
  }}).addTo(map);
  var ST = {{verified_official: "مؤكد رسمياً", reported_secondary: "بيانات ثانوية"}};
  markers.forEach(function (m) {{
    L.circleMarker([m.lat, m.lon], {{radius: 7, color: m.status === "verified_official" ? "#16745c" : "#8a5a00", fillOpacity: 0.65}})
      .addTo(map)
      .bindPopup("<b>" + m.name + "</b><br>" + (m.unit || "") + "<br><small>" + (ST[m.status] || "") + " — " + m.precision + "</small>");
  }});
}});
</script>
</body>
</html>
"""

open(os.path.join(ROOT, "index.html"), "w", encoding="utf-8").write(page)
open(os.path.join(ROOT, "robots.txt"), "w", encoding="utf-8").write("User-agent: *\nAllow: /\nSitemap: sitemap.xml\n")
open(os.path.join(ROOT, "sitemap.xml"), "w", encoding="utf-8").write(
    '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
    f"  <url><loc>{BASE_URL}/</loc><lastmod>{TODAY}</lastmod></url>\n</urlset>\n")
json.dump({"name": "دليل المحلة الكبرى", "short_name": "دليل المحلة", "lang": "ar", "dir": "rtl",
           "start_url": "./", "display": "standalone", "background_color": "#ffffff",
           "theme_color": "#123f34"},
          open(os.path.join(ROOT, "manifest.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print(json.dumps({"index_bytes": len(page.encode()), "search_index": len(idx),
                  "markers": len(markers), "unit_cards": len(unit_cards)}, ensure_ascii=False))
