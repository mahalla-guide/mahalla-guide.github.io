# -*- coding: utf-8 -*-
"""Build index.html + search index + sitemap/robots/manifest from data/*.json.
Counts are computed from the data at build time (Daleel reference convention).
Sections with no verified data are omitted, never faked.
"""
import json, os, html, unicodedata, datetime, shutil
from zoneinfo import ZoneInfo

from brand_identity import brand_html, brand_manifest

ROOT = os.environ.get("SITE_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BASE_URL = "https://www.daleelelmahalla.com"
ROBOTS_TXT = "# Search engines (Googlebot, Bingbot) remain allowed below.\n# AI training / extraction crawlers are not allowed to use this directory's data.\nUser-agent: GPTBot\nDisallow: /\n\nUser-agent: OAI-SearchBot\nDisallow: /\n\nUser-agent: ChatGPT-User\nDisallow: /\n\nUser-agent: ClaudeBot\nDisallow: /\n\nUser-agent: Claude-Web\nDisallow: /\n\nUser-agent: anthropic-ai\nDisallow: /\n\nUser-agent: Claude-SearchBot\nDisallow: /\n\nUser-agent: Google-Extended\nDisallow: /\n\nUser-agent: Applebot-Extended\nDisallow: /\n\nUser-agent: CCBot\nDisallow: /\n\nUser-agent: Bytespider\nDisallow: /\n\nUser-agent: Amazonbot\nDisallow: /\n\nUser-agent: Meta-ExternalAgent\nDisallow: /\n\nUser-agent: Meta-ExternalFetcher\nDisallow: /\n\nUser-agent: PerplexityBot\nDisallow: /\n\nUser-agent: Perplexity-User\nDisallow: /\n\nUser-agent: cohere-ai\nDisallow: /\n\nUser-agent: cohere-training-data-crawler\nDisallow: /\n\nUser-agent: Diffbot\nDisallow: /\n\nUser-agent: ImagesiftBot\nDisallow: /\n\nUser-agent: Omgilibot\nDisallow: /\n\nUser-agent: Omgili\nDisallow: /\n\nUser-agent: Timpibot\nDisallow: /\n\nUser-agent: YouBot\nDisallow: /\n\nUser-agent: AI2Bot\nDisallow: /\n\nUser-agent: Ai2Bot-Dolma\nDisallow: /\n\nUser-agent: AllenAI\nDisallow: /\n\nUser-agent: DeepSeekBot\nDisallow: /\n\nUser-agent: MistralAI-User\nDisallow: /\n\nUser-agent: PetalBot\nDisallow: /\n\nUser-agent: SemrushBot\nDisallow: /\n\nUser-agent: AhrefsBot\nDisallow: /\n\nUser-agent: MJ12bot\nDisallow: /\n\nUser-agent: DotBot\nDisallow: /\n\nUser-agent: DataForSeoBot\nDisallow: /\n\nUser-agent: Scrapy\nDisallow: /\n\nUser-agent: python-requests\nDisallow: /\n\nUser-agent: *\nAllow: /\nDisallow: /admin/\nDisallow: /data/\n\nSitemap: https://www.daleelelmahalla.com/sitemap.xml\n"
TODAY = datetime.datetime.now(ZoneInfo("Africa/Cairo")).date().isoformat()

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
for d in neighborhoods:
    idx.append({"name": d["name_ar"], "norm": norm(d["name_ar"]), "type": "district",
                "parent": "مدينة المحلة الكبرى", "status": d["verification_status"], "href": "district/" + d["id"] + "/"})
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
    return '<li><a href="village/' + v["id"] + '/">' + e(v["name_ar"]) + "</a>" + main + "</li>"
unit_cards = []
for u in sorted(units, key=lambda x: x["id"]):
    vs = sorted(by_unit.get(u["name_ar"], []), key=lambda r: (r["type"] != "main_village", r["name_ar"]))
    unit_cards.append(
        '<div class="unit" id="u' + u["id"] + '"><h3>' + e(u["name_ar"]) +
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
def _activity_count(n):
    if n == 1:
        return 'نشاط واحد'
    if n == 2:
        return 'نشاطان'
    if 3 <= n <= 10:
        return f'{n} أنشطة'
    return f'{n} نشاطاً'

cat_cells = "".join(
    '<a class="cell" href="category/' + c["slug"] + '/"><span class="ic" aria-hidden="true">◈</span><div><b>' + e(c["name_ar"]) +
    '</b><span>' + (_activity_count(biz_counts[c["slug"]]) if biz_counts.get(c["slug"]) else 'لا أنشطة بعد') +
    '</span></div></a>'
    for c in categories)

district_counts = {}
for r in biz:
    if r["location"].get("area_type") == "city" and r["location"].get("district_id"):
        district_counts[r["location"]["district_id"]] = district_counts.get(r["location"]["district_id"], 0) + 1
sector_note = (f'{len(biz)} سجل نشاط موثق ومراجع في ' +
               str(sum(1 for c in categories if biz_counts.get(c["slug"]))) +
               ' قطاعاً.')


# ---- share section (static content; official platform share URLs, pre-encoded) ----
from urllib.parse import quote as _q
_share_url = BASE_URL + "/"
_share_text = "دليل المحلة الكبرى — المدينة والقرى والخدمات في مكان واحد"
_wa = "https://wa.me/?text=" + _q(_share_text + " " + _share_url)
_fb = "https://www.facebook.com/sharer/sharer.php?u=" + _q(_share_url)
_tg = "https://t.me/share/url?url=" + _q(_share_url) + "&text=" + _q(_share_text)
_x  = "https://twitter.com/intent/tweet?text=" + _q(_share_text) + "&url=" + _q(_share_url)
_ico_share = '<svg class="ic" viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3v12"/><path d="m7 8 5-5 5 5"/><path d="M5 13v6a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2v-6"/></svg>'
_ico_link = '<svg class="ic" viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M10 13a5 5 0 0 0 7.5.5l3-3a5 5 0 0 0-7-7l-1.7 1.7"/><path d="M14 11a5 5 0 0 0-7.5-.5l-3 3a5 5 0 0 0 7 7l1.7-1.7"/></svg>'
_ico_wa = '<svg viewBox="0 0 24 24" width="20" height="20" fill="currentColor" aria-hidden="true"><path d="M12.04 2a9.9 9.9 0 0 0-8.5 14.96L2 22l5.2-1.5A9.9 9.9 0 1 0 12.04 2Zm5.8 14.06c-.24.68-1.4 1.3-1.95 1.35-.5.05-1.13.24-3.8-.8-3.2-1.26-5.24-4.53-5.4-4.74-.16-.21-1.3-1.73-1.3-3.3 0-1.57.82-2.34 1.11-2.66.29-.32.63-.4.84-.4h.6c.2 0 .46-.07.71.55.26.63.88 2.17.96 2.33.08.16.13.35.02.56-.1.21-.16.34-.31.53-.16.18-.33.42-.47.56-.16.16-.32.33-.14.64.18.32.82 1.35 1.76 2.18 1.2 1.08 2.22 1.41 2.54 1.57.32.16.5.13.69-.08.19-.21.79-.92 1-1.24.21-.32.42-.26.71-.16.29.11 1.85.87 2.17 1.03.32.16.53.24.6.37.08.13.08.77-.16 1.45Z"/></svg>'
_ico_fb = '<svg viewBox="0 0 24 24" width="20" height="20" fill="currentColor" aria-hidden="true"><path d="M13.5 21.9v-7.4h2.5l.4-2.9h-2.9V9.7c0-.84.23-1.4 1.44-1.4h1.56V5.7c-.27-.04-1.2-.12-2.27-.12-2.25 0-3.79 1.37-3.79 3.9v2.15H8v2.9h2.44v7.4a10 10 0 0 0 3.06 0Z"/></svg>'
_ico_tg = '<svg viewBox="0 0 24 24" width="20" height="20" fill="currentColor" aria-hidden="true"><path d="M21.9 4.6c.2-1-.6-1.7-1.5-1.3L2.7 9.6c-1 .4-1 1.9.1 2.2l4.5 1.4 1.7 5.3c.3.9 1.4 1.1 2 .4l2.5-2.6 4.4 3.2c.8.6 2 .1 2.2-.9l1.8-14ZM8.6 12.6l9.2-5.8c.2-.1.4.1.2.3l-7.6 6.9-.3 2.9-1.5-4.3Z"/></svg>'
_ico_x = '<svg viewBox="0 0 24 24" width="20" height="20" fill="currentColor" aria-hidden="true"><path d="M17.7 3H21l-7.2 8.2L22.3 21h-6.6l-5.2-6.2L4.6 21H1.3l7.7-8.8L1.7 3h6.8l4.7 5.6L17.7 3Zm-1.2 16h1.8L7.1 4.9H5.2L16.5 19Z"/></svg>'
share_section = (
'<section class="sec" id="share"><div class="wrap">\n'
'<div class="share-card">\n'
'<h2 id="share-title">' + _ico_share + ' انشر دليل المحلة الكبرى وساعدنا نوصل لكل الناس</h2>\n'
'<p class="share-desc">لو الموقع عجبك، شاركه مع أصحابك وأهلك وساعدنا نخلي كل خدمات المحلة ومعلوماتها أقرب لكل الناس.</p>\n'
'<div class="share-actions">\n'
'<button type="button" class="btn share-go" id="share-native">شارك دليل المحلة الكبرى مع أصحابك</button>\n'
'<button type="button" class="btn share-copy" id="share-copy">' + _ico_link + ' نسخ رابط الموقع</button>\n'
'</div>\n'
'<p class="share-msg" id="share-msg" role="status" aria-live="polite"></p>\n'
'<div class="share-platforms" id="share-platforms" aria-label="مشاركة عبر منصات التواصل">\n'
'<a class="share-plat" href="' + _wa + '" target="_blank" rel="noopener" aria-label="مشاركة عبر واتساب">' + _ico_wa + 'واتساب</a>\n'
'<a class="share-plat" href="' + _fb + '" target="_blank" rel="noopener" aria-label="مشاركة عبر فيسبوك">' + _ico_fb + 'فيسبوك</a>\n'
'<a class="share-plat" href="' + _tg + '" target="_blank" rel="noopener" aria-label="مشاركة عبر تيليجرام">' + _ico_tg + 'تيليجرام</a>\n'
'<a class="share-plat" href="' + _x + '" target="_blank" rel="noopener" aria-label="مشاركة عبر إكس">' + _ico_x + 'إكس</a>\n'
'</div>\n'
'</div>\n'
'</div></section>\n')

ld = {
    "@context": "https://schema.org", "@type": "WebSite",
    "@id": BASE_URL + "/#website", "url": BASE_URL + "/",
    "name": "دليل المحلة الكبرى",
    "alternateName": ["دليل المحلة", "Mahalla El-Kubra Guide"],
    "inLanguage": "ar-EG",
    "about": {"@type": "City", "name": "المحلة الكبرى",
              "geo": {"@type": "GeoCoordinates", "latitude": city["coordinates"]["lat"], "longitude": city["coordinates"]["lon"]},
              "containedInPlace": {"@type": "AdministrativeArea", "name": "محافظة الغربية، مصر"}},
    "publisher": {"@type": "Organization", "@id": BASE_URL + "/#organization",
                  "name": "دليل المحلة الكبرى",
                  "alternateName": ["دليل المحلة", "Mahalla El-Kubra Guide"],
                  "url": BASE_URL + "/",
                  "email": "info@daleelelmahalla.com",
                  "logo": BASE_URL + "/assets/images/logo-icon.png",
                  "areaServed": [{"@type": "City", "name": "المحلة الكبرى"},
                                 {"@type": "AdministrativeArea", "name": "مركز المحلة الكبرى، محافظة الغربية، مصر"}],
                  "sameAs": ["https://www.facebook.com/daleelelmahalla"]},
    "potentialAction": {"@type": "SearchAction",
                        "target": {"@type": "EntryPoint", "urlTemplate": BASE_URL + "/browse/?q={search_term_string}"},
                        "query-input": "required name=search_term_string"},
}

page = f"""<!DOCTYPE html>
<html lang="ar-EG" dir="rtl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>دليل المحلة الكبرى | المدينة والقرى والخدمات في مكان واحد</title>
<meta name="description" content="دليل المحلة الكبرى لمدينة المحلة وقرى المركز بمحافظة الغربية: أرقام وعناوين المحلات والمطاعم والعيادات والصيدليات والخدمات والأنشطة في مكان واحد.">
<meta property="og:type" content="website">
<meta property="og:title" content="دليل المحلة الكبرى">
<meta property="og:description" content="أرقام وعناوين المحلات والمطاعم والعيادات والخدمات في مدينة المحلة الكبرى وقرى المركز.">
<meta property="og:locale" content="ar_EG"><meta property="og:site_name" content="دليل المحلة الكبرى"><meta name="twitter:card" content="summary_large_image">
<link rel="canonical" href="{BASE_URL}/">
<link rel="alternate" hreflang="ar-eg" href="{BASE_URL}/">
<link rel="alternate" hreflang="x-default" href="{BASE_URL}/">
<meta name="geo.region" content="EG-GH">
<meta name="geo.placename" content="المحلة الكبرى، محافظة الغربية، مصر">
<meta property="og:url" content="{BASE_URL}/">
<meta property="og:image" content="{BASE_URL}/assets/images/og-ar.png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta name="theme-color" content="#123f34">
<link rel="manifest" href="manifest.json">
<link rel="stylesheet" href="assets/css/style.css">
<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>
</head>
<body>
<a class="skip" href="#main">تخطَّ إلى المحتوى</a>
<header class="hdr"><div class="wrap">
<a class="logo" href="./"><svg viewBox="0 0 34 34" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><rect x="4" y="4" width="26" height="26" rx="3"/><path d="M4 13h26M4 22h26M13 4v26M22 4v26"/></svg><span>دليل المحلة الكبرى<small>MAHALLA EL-KUBRA GUIDE</small></span></a>
<nav class="nav" aria-label="القائمة الرئيسية">
<a href="./" aria-current="page">الرئيسية</a><a href="categories/">الأنشطة</a><a href="villages/">القرى</a><a href="add/">أضف نشاطك</a><details class="nav-more"><summary>المزيد</summary><div class="nav-more-menu"><a href="local-units/">الوحدات</a><a href="map/">الخريطة</a><a href="browse/">تصفح وفلترة</a><a href="blog/">المقالات</a><a href="contact/">تواصل معنا</a></div></details>
</nav>
<div class="tools"><button class="btn" data-theme-toggle aria-pressed="false">الوضع الليلي</button></div>
</div></header>

<main id="main">
<section class="hero"><div class="wrap">
<h1>دليل المحلة الكبرى</h1>
<p>المدينة والقرى والعزب والخدمات والأنشطة المحلية في مكان واحد.</p>
<form class="sbox" role="search" onsubmit="return false">
<div class="fld" data-search><label for="q">ابحث في مدينة المحلة الكبرى وقراها</label><input id="q" type="search" autocomplete="off" aria-describedby="q-help" placeholder="🔍 قولي بتدوّر على مين… وأنا أجيبهولك"><div class="sug" hidden></div></div>
<button class="btn pri" type="submit">بحث</button>
</form>
<p class="hint" id="q-help">يشمل البحث الوحدات المحلية والقرى والعزب في مركز المحلة الكبرى، والأنشطة والقطاعات المسجلة في المدينة والقرى.</p>
</div></section>

<section class="stats"><div class="wrap">
<div class="stat"><b>{len(units)}</b><span>وحدة محلية</span></div>
<div class="stat"><b>{len(villages)}</b><span>قرية</span></div>
<div class="stat"><b>{len(biz)}</b><span>سجل نشاط</span></div>
<div class="stat"><b>{len(categories)}</b><span>قطاعاً</span></div>
<div class="src">الأعداد محسوبة من بيانات الدليل الفعلية عند البناء — {TODAY}</div>
</div></section>

<section class="sec" id="categories"><div class="wrap">
<div class="sechead"><h2>القطاعات الرئيسية</h2></div>
<p class="sub">{sector_note}</p>
<div class="sectors">{cat_cells}</div>
</div></section>

{share_section}
<section class="sec" id="city"><div class="wrap">
<h2>دليل مدينة المحلة الكبرى</h2>
<p class="sub">عاصمة الغزل والنسيج في مصر — مركز محافظة الغربية.</p>
<ul class="prose">
<li><a href="district/n001/">حي أول</a> ({district_counts.get("n001", 0)} نشاطاً) و<a href="district/n002/">حي ثانٍ</a> ({district_counts.get("n002", 0)} نشاطاً)، و11 شياخة.</li>
</ul>
</div></section>

<section class="sec" id="units"><div class="wrap">
<h2>الوحدات المحلية وقرى مركز المحلة الكبرى</h2>
<p class="sub">{len(units)} وحدة محلية، {len(villages)} قرية مسماة.</p>
<div class="units">{"".join(unit_cards)}</div>
</div></section>

<section class="sec" id="map-sec"><div class="wrap">
<h2>الخريطة التفاعلية</h2>
<p class="sub">استكشف مواقع القرى والأنشطة على الخريطة.</p>
<div id="map" role="application" aria-label="خريطة قرى مركز المحلة الكبرى"></div>
</div></section>

<section class="sec" id="contribute"><div class="wrap prose">
<h2>أضف نشاطك التجاري</h2>
<p>باب مساهمات السكان مفتوح: أضف نشاطك، اقترح قرية أو عزبة، صحّح رقماً أو عنواناً، أو بلّغ عن نشاط مغلق.</p>
<p><a class="btn pri" href="add/">أضف نشاطك الآن</a></p>
<p><b>قاعدة ثابتة:</b> مساهمات السكان تمر بمراجعة قبل النشر. أما الأنشطة الواردة من المصادر الموثوقة وفيها رقم جوال، فتُعتمد وتُنشر آلياً، وما عداها ينتظر المراجعة.</p>
</div></section>

<section class="sec" id="about"><div class="wrap prose">
<h2>عن الدليل</h2>
<p><strong>دليل المحلة</strong> هو الصيغة القصيرة لاسم الدليل، ويجمع مدينة المحلة الكبرى وقرى المركز وعزبها وخدماتها وأنشطتها المحلية في مكان واحد يسهل البحث فيه والوصول إلى العناوين وأرقام التواصل المنشورة.</p>
<ul>
<li>بيانات موثقة ومراجعة من إدارة الدليل، ويظهر للزائر ما تم اعتماده فقط.</li>
<li>لا نكتب بيانات اتصال أو عناوين من عندنا، ولا نعرض تقييمات أو مراجعات.</li>
<li>الحقول غير المتوفرة تُخفى ولا تُملأ بقيم افتراضية.</li>
</ul>
</div></section>
</main>

<footer class="ftr"><div class="wrap">
<div class="grid">
<div><h3>دليل المحلة الكبرى</h3><p>مرجع رقمي محلي للمدينة والقرى: خدمات وأنشطة ومعلومات محلية، بلا تقييمات ولا مراجعات.</p></div>
<div><h3>الأقسام</h3><ul><li><a href="#city">المدينة والمركز</a></li><li><a href="#categories">القطاعات</a></li><li><a href="map/">الخريطة</a></li><li><a href="browse/">تصفح وفلترة</a></li><li><a href="add/">أضف نشاطك</a></li><li><a href="about/">عن الدليل</a></li><li><a href="blog/">المقالات</a></li><li><a href="contact/">تواصل معنا</a></li><li><a href="mailto:info@daleelelmahalla.com"><span dir="ltr">info@daleelelmahalla.com</span></a></li></ul></div>
</div>
<div class="base"><span>© {TODAY[:4]} دليل المحلة الكبرى</span></div>
</div></footer>

<script src="assets/js/main.js" defer></script>
<script src="assets/js/combobox.js" defer></script>
<script src="assets/js/search.js" defer></script>\n<script src="assets/js/share.js" defer></script>
<script>
(function () {{
  var started = false;
  function initMap() {{
    if (started || !window.L) return;
    started = true;
    var markers = {markers_js};
    var map = L.map("map").setView([{city["coordinates"]["lat"]}, {city["coordinates"]["lon"]}], 11);
    L.tileLayer("https://tile.openstreetmap.org/{{z}}/{{x}}/{{y}}.png", {{
      attribution: "&copy; OpenStreetMap contributors", maxZoom: 18
    }}).addTo(map);
    markers.forEach(function (m) {{
      L.circleMarker([m.lat, m.lon], {{radius: 7, color: "#16745c", fillOpacity: 0.65}})
        .addTo(map)
        .bindPopup("<b>" + m.name + "</b><br>" + (m.unit || "") + "<br><small>" + m.precision + "</small>");
    }});
  }}
  function loadLeaflet() {{
    if (window.L) {{ initMap(); return; }}
    var css = document.createElement("link");
    css.rel = "stylesheet";
    css.href = "https://unpkg.com/leaflet@1.9.4/dist/leaflet.css";
    css.integrity = "sha256-p4NxAoJBhIIN+hmNHrzRCf9tD/miZyoHS5obTRR9BMY=";
    css.crossOrigin = "";
    document.head.appendChild(css);
    var js = document.createElement("script");
    js.src = "https://unpkg.com/leaflet@1.9.4/dist/leaflet.js";
    js.integrity = "sha256-20nQCchB9co0qIjJZRGuk2/Z9VM+kNiyxNV1lvTlZBo=";
    js.crossOrigin = "";
    js.onload = initMap;
    document.body.appendChild(js);
  }}
  var sec = document.getElementById("map-sec") || document.getElementById("map");
  if (sec && "IntersectionObserver" in window) {{
    var io = new IntersectionObserver(function (entries) {{
      if (entries.some(function (en) {{ return en.isIntersecting; }})) {{
        io.disconnect();
        loadLeaflet();
      }}
    }}, {{rootMargin: "300px"}});
    io.observe(sec);
  }} else {{
    loadLeaflet();
  }}
}})();
</script>
</body>
</html>
"""

open(os.path.join(ROOT, "index.html"), "w", encoding="utf-8").write(brand_html(page, "index.html"))
# Root /favicon.ico (browsers request it by default; was 404)
shutil.copyfile(os.path.join(ROOT,"assets/images/favicon.ico"), os.path.join(ROOT,"favicon.ico"))
open(os.path.join(ROOT, "robots.txt"), "w", encoding="utf-8").write(ROBOTS_TXT)
open(os.path.join(ROOT, "sitemap.xml"), "w", encoding="utf-8").write(
    '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
    f"  <url><loc>{{BASE_URL}}/</loc></url>\n</urlset>\n")
json.dump(brand_manifest({"name": "دليل المحلة الكبرى", "short_name": "دليل المحلة", "lang": "ar", "dir": "rtl",
           "start_url": "./", "display": "standalone", "background_color": "#ffffff",
           "theme_color": "#123f34"}),
          open(os.path.join(ROOT, "manifest.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print(json.dumps({"index_bytes": len(page.encode()), "search_index": len(idx),
                  "markers": len(markers), "unit_cards": len(unit_cards)}, ensure_ascii=False))
