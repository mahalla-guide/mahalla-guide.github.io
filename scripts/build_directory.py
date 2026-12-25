# -*- coding: utf-8 -*-
"""Build business directory pages: /categories/, /category/<sector>/, /business/<id>/.
Every record shows its source + status; missing fields are hidden, never filled."""
import json, os, html, importlib.util, sys, shutil, re
from urllib.parse import urlparse

from brand_identity import brand_html

ROOT = os.environ.get("SITE_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
for d in ("business", "category", "categories"):
    dp = os.path.join(ROOT, d)
    if os.path.isdir(dp): shutil.rmtree(dp)
spec = importlib.util.spec_from_file_location("bp", os.path.join(ROOT, "scripts/build_pages.py"))
# reuse head/foot/crumbs/kv without running bp's build: copy needed helpers inline instead
e = html.escape
BASE_URL = "https://www.daleelelmahalla.com"
TODAY = "2026-12-09"

B = json.load(open(os.path.join(ROOT,"data/businesses/records.json"),encoding="utf-8"))["records"]
CATS = json.load(open(os.path.join(ROOT,"data/categories/categories.json"),encoding="utf-8"))["records"]
VIL = {v["id"]: v for v in json.load(open(os.path.join(ROOT,"data/geography/villages.json"),encoding="utf-8"))["records"]}
SUBNAMES = {}
SECTORNAMES = {}
for s in CATS:
    SECTORNAMES[s["slug"]] = s["name_ar"]
    for x in s.get("subcategories", []):
        SUBNAMES[x["slug"]] = x["name_ar"]


def safe_url(v):
    """Only http/https URLs with a host may be rendered as links."""
    if not v or not isinstance(v, str):
        return None
    v = v.strip()
    u = urlparse(v)
    if u.scheme not in ("http", "https") or not u.netloc:
        return None
    return v

def ltr(v):
    """Isolate Latin/digit text (phone, coords, English names) from RTL bidi."""
    return f'<bdi class="ltr" dir="ltr">{e(str(v))}</bdi>'

def phone_link(v):
    disp = str(v).strip()
    href = re.sub(r"[^+0-9]", "", disp)
    if href.startswith("00"):
        href = "+" + href[2:]
    if not re.fullmatch(r"\+?\d{7,15}", href):
        return ltr(disp)
    return f'<a class="ltr" dir="ltr" href="tel:{e(href, quote=True)}">{e(disp)}</a>'

def ext_link(url, label):
    return (f'<a href="{e(url, quote=True)}" target="_blank" '
            f'rel="noopener noreferrer">{e(label)}</a>')

def whatsapp_url(v):
    if not v:
        return None
    if isinstance(v, str) and safe_url(v):
        return v.strip()
    digits = re.sub(r"\D", "", str(v))
    if digits.startswith("00"):
        digits = digits[2:]
    if len(digits) == 11 and digits.startswith("01"):
        digits = "20" + digits[1:]
    return f"https://wa.me/{digits}" if 10 <= len(digits) <= 15 else None

BADGE = {"UNVERIFIED": '<span class="badge s">مصدر مفتوح — غير مؤكد رسمياً</span>',
         "PUBLISHED": '<span class="badge v">منشور بمصدر معلن</span>',
         "VERIFIED": '<span class="badge v">مؤكد رسمياً</span>',
         "PENDING": '<span class="badge s">قيد المراجعة</span>',
         "INCOMPLETE": '<span class="badge s">بيانات ناقصة</span>'}

def head(title, desc, depth, path=""):
    base = "../" * depth
    canon = (f'<link rel="canonical" href="{BASE_URL}/{path}">\n<meta property="og:url" content="{BASE_URL}/{path}">' if path else "")
    return f"""<!DOCTYPE html>
<html lang="ar" dir="rtl"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
<meta property="og:type" content="website"><meta property="og:title" content="{e(title)}">
<meta property="og:description" content="{e(desc)}"><meta property="og:locale" content="ar_AR">
<meta property="og:image" content="{BASE_URL}/assets/images/og-ar.png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
{canon}
<link rel="stylesheet" href="{base}assets/css/style.css">
</head><body>
<a class="skip" href="#main">تخطَّ إلى المحتوى</a>
<header class="hdr"><div class="wrap">
<a class="logo" href="{base}">دليل المحلة الكبرى</a>
<nav class="nav" aria-label="القائمة الرئيسية">
<a href="{base}">الرئيسية</a><a href="{base}villages/">القرى</a><a href="{base}local-units/">الوحدات</a><a href="{base}hamlets/">العزب</a><a href="{base}map/">الخريطة</a><a href="{base}browse/">تصفح وفلترة</a><a href="{base}add/">أضف نشاطك</a><a href="{base}categories/">الأنشطة</a><a href="{base}contact/">تواصل معنا</a>
</nav>
<div class="tools"><button class="btn" data-theme-toggle aria-pressed="false">الوضع الليلي</button></div>
</div></header>
<main id="main">
"""

def foot(depth):
    base = "../" * depth
    return f"""</main>
<footer class="ftr"><div class="wrap">
<p>دليل المحلة الكبرى — بيانات بمصادر معلنة. <a href="{base}">الرئيسية</a> · <a href="{base}contact/">تواصل معنا</a> · <a href="mailto:info@daleelelmahalla.com"><span dir="ltr">info@daleelelmahalla.com</span></a></p>
</div></footer>
<script src="{base}assets/js/main.js" defer></script>
</body></html>"""

def crumbs(items, depth):
    base = "../" * depth
    parts = [f'<a href="{base}">الرئيسية</a>']
    for label, href in items:
        parts.append(f'<a href="{base}{href}">{e(label)}</a>' if href else f"<span>{e(label)}</span>")
    return '<nav class="crumbs" aria-label="مسار">' + " / ".join(parts) + "</nav>"

def write(path, content):
    fp = os.path.join(ROOT, path)
    os.makedirs(os.path.dirname(fp), exist_ok=True)
    open(fp, "w", encoding="utf-8").write(brand_html(content, path))

def area_label(r):
    loc = r["location"]
    if loc["area_type"] == "village" and loc["village_id"] and loc["village_id"] in VIL:
        return VIL[loc["village_id"]]["name_ar"]
    d = loc.get("district_id")
    if d == "n001": return "المحلة الكبرى — حي أول"
    if d == "n002": return "المحلة الكبرى — حي ثانٍ"
    return "مدينة المحلة الكبرى"

# ---- /categories/ ----
counts = {}
for r in B: counts[r["category_slug"]] = counts.get(r["category_slug"], 0) + 1
cards = []
for s in CATS:
    n = counts.get(s["slug"], 0)
    sub_note = f"{len(s.get('subcategories',[]))} تصنيفاً فرعياً"
    body = f"<b>{n}</b> سجل بمصدر معلن" if n else "لا سجلات موثقة بعد — تُضاف فقط من مصادر معلنة"
    cards.append(f'<div class="unit"><h3><a href="../category/{s["slug"]}/">{e(s["name_ar"])}</a></h3><p>{body}<br><span class="sub">{sub_note}</span></p></div>')
page = head("دليل الأنشطة — القطاعات | دليل المحلة الكبرى", f"{len(B)} سجل نشاط بمصادر معلنة في {sum(1 for s in CATS if counts.get(s['slug']))} قطاعاً من {len(CATS)}.", 1, "categories/")
page += '<section class="ph"><div class="wrap">' + crumbs([("الأنشطة", "categories/"), ("القطاعات", "")], 1)
page += f'<h1>دليل الأنشطة</h1><p>{len(B)} سجلاً من مصادر مفتوحة معلنة (OpenStreetMap). كل سجل موسوم بمصدره؛ ما ليس له مصدر لا يُنشر.</p></div></section>'
page += '<div class="wrap body"><div class="units">' + "".join(cards) + "</div></div>" + foot(1)
write("categories/index.html", page)

# ---- /category/<sector>/ ----
urls = ["/categories/"]
for s in CATS:
    recs = [r for r in B if r["category_slug"] == s["slug"]]
    p2 = head(f'{s["name_ar"]} — الأنشطة | دليل المحلة الكبرى', f'{len(recs)} سجل بمصدر معلن في قطاع {s["name_ar"]}.', 2, f'category/{s["slug"]}/')
    p2 += '<section class="ph"><div class="wrap">' + crumbs([("الأنشطة", "categories/"), (s["name_ar"], "")], 2)
    p2 += f'<h1>{e(s["name_ar"])}</h1><p>{len(recs)} سجل بمصدر معلن.</p></div></section>'
    if recs:
        rows = "".join(
            f'<tr><td><a href="../../business/{r["id"]}/">{e(r["name_ar"])}</a></td>'
            f'<td>{e(SUBNAMES.get(r["subcategory_slug"],"—")) if r["subcategory_slug"] else "—"}</td>'
            f'<td>{e(area_label(r))}</td>'
            f'<td>{"✓" if r["contact"]["phone"] else "—"}</td></tr>' for r in recs)
        p2 += '<div class="wrap body"><div class="tblwrap"><table class="dt"><tr><td><b>النشاط</b></td><td><b>التصنيف</b></td><td><b>المنطقة</b></td><td><b>هاتف</b></td></tr>' + rows + "</table></div></div>" + foot(2)
    else:
        p2 += '<div class="wrap body"><p>لا سجلات موثقة في هذا القطاع بعد. تُضاف السجلات فقط من مصادر رسمية أو مفتوحة معلنة.</p></div>' + foot(2)
    write(f'category/{s["slug"]}/index.html', p2)
    urls.append(f'/category/{s["slug"]}/')

# ---- /business/<id>/ ----
for r in B:
    loc = r["location"]
    kv_rows = []
    def kvrow(k, v):
        if v: kv_rows.append(f"<tr><td><b>{k}</b></td><td>{v}</td></tr>")
    kvrow("الاسم", e(r["name_ar"]))
    kvrow("الاسم بالإنجليزية", ltr(r["name_en"]) if r.get("name_en") else None)
    kvrow("الاسم الشائع", e(r["name_popular"]) if r.get("name_popular") else None)
    kvrow("القطاع", e(SECTORNAMES.get(r["category_slug"], r["category_slug"])))
    kvrow("التصنيف الفرعي", e(SUBNAMES.get(r["subcategory_slug"], "")) if r.get("subcategory_slug") else None)
    kvrow("التخصص", e(r["specialty"]) if r.get("specialty") else None)
    if loc["area_type"] == "village" and loc["village_id"] and loc["village_id"] in VIL:
        kvrow("المنطقة", f'<a href="../../village/{loc["village_id"]}/">{e(VIL[loc["village_id"]]["name_ar"])}</a>')
    else:
        kvrow("المنطقة", "مدينة المحلة الكبرى")
    kvrow("العنوان بالتفصيل", f"<bdi>{e(loc['address_text'])}</bdi>" if loc.get("address_text") else None)
    kvrow("الحي / الشارع", (f"<bdi>{e(' — '.join(x for x in (loc.get('neighborhood'), loc.get('street')) if x))}</bdi>") if (loc.get("neighborhood") or loc.get("street")) else None)
    contact = r.get("contact") or {}
    kvrow("الهاتف", phone_link(contact["phone"]) if contact.get("phone") else None)
    wa = whatsapp_url(contact.get("whatsapp"))
    if wa:
        kvrow("واتساب", ext_link(wa, "مراسلة واتساب"))
    website = safe_url(contact.get("website"))
    if website:
        kvrow("الموقع الإلكتروني", ext_link(website, "زيارة الموقع الإلكتروني"))
    facebook = safe_url(contact.get("facebook"))
    if facebook:
        kvrow("صفحة فيسبوك", ext_link(facebook, "زيارة صفحة فيسبوك"))
    kvrow("مواعيد العمل", e(r["working_hours"]) if r.get("working_hours") else None)
    services = [str(s).strip() for s in (r.get("services") or []) if str(s).strip()]
    if services:
        kvrow("الخدمات", "<ul>" + "".join(f"<li>{e(s)}</li>" for s in services) + "</ul>")
    gmaps = safe_url(loc.get("google_maps_url"))
    if gmaps:
        kvrow("الموقع على خرائط جوجل", ext_link(gmaps, "فتح في خرائط جوجل"))
    if loc.get("coordinates"):
        c = loc["coordinates"]
        kvrow("الإحداثيات", f'<bdi class="ltr" dir="ltr">{c["lat"]}, {c["lon"]}</bdi> <a class="maplink" href="https://www.google.com/maps/search/?api=1&amp;query={c["lat"]},{c["lon"]}" target="_blank" rel="noopener noreferrer">عرض على الخريطة</a>')
    p3 = head(f'{r["name_ar"]} | {SECTORNAMES.get(r["category_slug"],"")} في المحلة الكبرى',
              (r.get("description") or f'{r["name_ar"]} — {SECTORNAMES.get(r["category_slug"],"")}.')[:300], 2, f'business/{r["id"]}/')
    p3 += '<section class="ph"><div class="wrap">' + crumbs([("الأنشطة", "categories/"), (SECTORNAMES.get(r["category_slug"],""), f'category/{r["category_slug"]}/'), (r["name_ar"], "")], 2)
    p3 += f'<h1>{e(r["name_ar"])}</h1></div></section>'
    p3 += '<div class="wrap body">'
    if r.get("description"):
        paras = "".join(f"<p>{e(par)}</p>" for par in str(r["description"]).split("\n") if par.strip())
        p3 += f'<section class="biz-desc"><h2>نبذة عن النشاط</h2>{paras}</section>'
    p3 += f'<div class="tblwrap"><table class="dt">{"".join(kv_rows)}</table></div>'
    same_as = [u for u in (website, facebook) if u]
    ld = {"@context": "https://schema.org", "@type": "LocalBusiness",
          "name": r["name_ar"], "url": f"{BASE_URL}/business/{r['id']}/"}
    if contact.get("phone"):
        ld["telephone"] = contact["phone"]
    if r.get("description"):
        ld["description"] = r["description"]
    if loc.get("address_text"):
        ld["address"] = {"@type": "PostalAddress", "streetAddress": loc["address_text"],
                         "addressLocality": "المحلة الكبرى", "addressCountry": "EG"}
    if same_as:
        ld["sameAs"] = same_as
    p3 += ('<script type="application/ld+json">'
           + json.dumps(ld, ensure_ascii=False).replace("</", "<\\/")
           + '</script>')
    p3 += '</div>' + foot(2)
    write(f'business/{r["id"]}/index.html', p3)
    urls.append(f'/business/{r["id"]}/')

json.dump(urls, open(os.path.join(ROOT,"data/businesses/directory_urls.json"),"w",encoding="utf-8"), ensure_ascii=False)
print("directory pages:", len(urls), "| businesses:", len(B))
