# -*- coding: utf-8 -*-
"""Build business directory pages: /categories/, /category/<sector>/, /business/<id>/.
Data source is admin-only (Yusuf, 2026-12-30): source_name/sources stay in the
record for the admin list and licence attribution (LICENSE-DATA.md), but no
source text is rendered on public activity pages. Missing fields stay hidden."""
import json, os, html, importlib.util, sys, shutil, re
from urllib.parse import urlparse, quote

from brand_identity import brand_html
import sector_content

ROOT = os.environ.get("SITE_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
for d in ("business", "category", "categories"):
    dp = os.path.join(ROOT, d)
    if os.path.isdir(dp): shutil.rmtree(dp)
spec = importlib.util.spec_from_file_location("bp", os.path.join(ROOT, "scripts/build_pages.py"))
# reuse head/foot/crumbs/kv without running bp's build: copy needed helpers inline instead
e = html.escape
BASE_URL = "https://www.daleelelmahalla.com"
TODAY = "2026-12-09"
# Last template/content change affecting every directory page; lastmod
# never claims older than this (honest lastmod, SEO audit 2027-01-02).
TEMPLATE_CHANGED = "2027-01-02"
def _cairo_year():
    try:
        from datetime import datetime as _d
        from zoneinfo import ZoneInfo as _z
        return _d.now(_z("Africa/Cairo")).year
    except Exception:
        from datetime import datetime as _d
        return _d.now().year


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

BADGE = {"UNVERIFIED": '<span class="badge s">قيد التحقق</span>',
         "PUBLISHED": '<span class="badge v">منشور</span>',
         "VERIFIED": '<span class="badge v">مؤكد رسمياً</span>',
         "PENDING": '<span class="badge s">قيد المراجعة</span>',
         "INCOMPLETE": '<span class="badge s">بيانات ناقصة</span>'}

def activity_image(r):
    """Admin-uploaded activity image only: exact public bucket path."""
    u = str((r or {}).get("image_url") or "").strip()
    return u if re.fullmatch(
        r"https://icpqzsemkqnelijqzllh\.supabase\.co/storage/v1/object/public/"
        r"business-images/[A-Za-z0-9._~%/-]+", u) else ""

def head(title, desc, depth, path="", noindex=False, image=""):
    base = "../" * depth
    canon = (f'<link rel="canonical" href="{BASE_URL}/{path}">\n<meta property="og:url" content="{BASE_URL}/{path}">' if path else "")
    return f"""<!DOCTYPE html>
<html lang="ar-EG" dir="rtl"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
<meta property="og:type" content="website"><meta property="og:title" content="{e(title)}">
<meta property="og:description" content="{e(desc)}"><meta property="og:locale" content="ar_EG"><meta property="og:site_name" content="دليل المحلة الكبرى">
<meta name="twitter:card" content="summary_large_image"><meta name="twitter:title" content="{e(title)}"><meta name="twitter:description" content="{e(desc)}">
{('<meta name="robots" content="noindex,follow">' if noindex else '')}
<meta property="og:image" content="{e(image or BASE_URL + '/assets/images/og-ar.png', quote=True)}">
<meta name="twitter:image" content="{e(image or BASE_URL + '/assets/images/og-ar.png', quote=True)}">
{'' if image else '<meta property="og:image:width" content="1200">' + chr(10) + '<meta property="og:image:height" content="630">'}
{canon}
<link rel="stylesheet" href="{base}assets/css/style.css">
</head><body>
<a class="skip" href="#main">تخطَّ إلى المحتوى</a>
<header class="hdr"><div class="wrap">
<a class="logo" href="{base}">دليل المحلة الكبرى</a>
<nav class="nav" aria-label="القائمة الرئيسية">
<a href="{base}">الرئيسية</a><a href="{base}categories/">الأنشطة</a><a href="{base}villages/">القرى</a><a href="{base}add/">أضف نشاطك</a><details class="nav-more"><summary>المزيد</summary><div class="nav-more-menu"><a href="{base}local-units/">الوحدات</a><a href="{base}map/">الخريطة</a><a href="{base}browse/">تصفح وفلترة</a><a href="{base}blog/">المقالات</a><a href="{base}contact/">تواصل معنا</a></div></details>
</nav>
<div class="tools"><button class="btn" data-theme-toggle aria-pressed="false">الوضع الليلي</button></div>
</div></header>
<main id="main">
"""

def foot(depth):
    base = "../" * depth
    return f"""</main>
<footer class="ftr"><div class="wrap">
<p>دليل المحلة الكبرى — بيانات موثقة ومراجعة من إدارة الدليل. <a href="{base}">الرئيسية</a> · <a href="{base}about/">عن الدليل</a> · <a href="{base}blog/">المقالات</a> · <a href="{base}contact/">تواصل معنا</a> · <a href="mailto:info@daleelelmahalla.com"><span dir="ltr">info@daleelelmahalla.com</span></a></p>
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

_SOURCE_SENTENCE_RES = [
    # source-attribution segment appended to auto descriptions
    re.compile(r"\s*مصدر البيانات\s*:(?:[^.]|\.(?=\d))*\.?"),
    # «المصدر: https://www.openstreetmap.org/node/…»
    re.compile(r"\s*المصدر\s*:\s*https?://\S+"),
    # Deltawy import note about data published in that source
    re.compile(r"\s*بيانات منشورة في مصدر(?:[^.]|\.(?=\d))*\.?"),
    # Proposal fallback descriptions naming the registry they came from
    re.compile(r"\s*(?:نشاط|مسجد|مكان|سجل) مسجل في "
               r"(?:Overture Maps|OpenStreetMap|ويكي بيانات|Wikidata)(?:[^.]|\.(?=\d))*\.?"),
    re.compile(r"\s*[—-]\s*العنوان التفصيلي غير مذكور بالمصدر\.?"),
    re.compile(r"\s*بيانات بمصدر معلن في الصفحة\.?"),
    # «تصنيف Overture: food_service» specialty/description leak (admin-only source)
    re.compile(r"\s*تصنيف\s+(?:Overture|OpenStreetMap|Wikidata)[^.!؟\n]*[.!؟]?"),
]

def public_description(desc):
    """Description as visitors may see it: source-attribution sentences are
    removed, the rest of the admin-approved text is kept verbatim. The stored
    record is untouched, so the admin still sees the original wording."""
    if not desc:
        return None
    text = str(desc)
    for rx in _SOURCE_SENTENCE_RES:
        text = rx.sub("", text)
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in text.split("\n")]
    text = "\n".join(ln for ln in lines if ln).strip()
    return text or None


def public_specialty(v):
    """Specialty as visitors may see it: source-classification values
    («تصنيف Overture: …») are admin-only and never rendered publicly."""
    if not v:
        return None
    text = str(v).strip()
    if re.search(r"Overture|OpenStreetMap|Wikidata|تصنيف\s+\w+\s*:", text):
        return None
    return text or None

def meta_desc(text, limit=158):
    """Meta description: complete sentences only, never cut mid-word (SEO 2027-01-02)."""
    text = " ".join(str(text).split())
    if len(text) <= limit:
        return text
    out = ""
    for sent in re.split(r"(?<=[.!؟])\s+", text):
        cand = (out + " " + sent).strip()
        if len(cand) <= limit:
            out = cand
        else:
            break
    if len(out) >= 100:
        return out
    return text[:limit - 1].rsplit(" ", 1)[0].rstrip("،؛:") + "."

_DAYS = {"الاثنين": "Mo", "الثلاثاء": "Tu", "الأربعاء": "We", "الخميس": "Th",
         "الجمعة": "Fr", "السبت": "Sa", "الأحد": "Su"}
def _hour(tok, pm_hint=False):
    m = re.fullmatch(r"(\d{1,2})(?::(\d{2}))?\s*(ص|م)?", tok.strip())
    if not m:
        return None
    h, mi, ap = int(m.group(1)), int(m.group(2) or 0), m.group(3)
    if h > 24 or mi > 59:
        return None
    if ap == "م" and h < 12:
        h += 12
    elif ap == "ص" and h == 12:
        h = 0
    elif not ap and pm_hint and h < 12:
        h += 12
    return f"{h:02d}:{mi:02d}"
def opening_hours_schema(text):
    """Arabic working-hours text -> schema.org openingHours list.
    Returns [] when any part cannot be parsed exactly (never guess)."""
    if not text:
        return []
    text = str(text).strip()
    if "24 ساعة" in text:
        return ["Mo-Su 00:00-24:00"]
    out = []
    for seg in re.split(r"[؛;]", text):
        seg = seg.strip()
        if not seg or ":" not in seg:
            return []
        day, rest = seg.split(":", 1)
        day = day.strip()
        if "مغلق" in rest:
            continue
        code = "Mo-Su" if day in ("يومياً", "يوميا", "كل يوم") else _DAYS.get(day)
        if not code:
            return []
        for rng in re.split(r"[,،]", rest):
            parts = rng.split("إلى")
            if len(parts) != 2:
                return []
            end = _hour(parts[1])
            start = _hour(parts[0], pm_hint=parts[1].strip().endswith("م"))
            if not start or not end:
                return []
            out.append(f"{code} {start}-{end}")
    return out

def area_label(r):
    loc = r["location"]
    if loc["area_type"] == "village" and loc["village_id"] and loc["village_id"] in VIL:
        return VIL[loc["village_id"]]["name_ar"]
    d = loc.get("district_id")
    if d == "n001": return "المحلة الكبرى — حي أول"
    if d == "n002": return "المحلة الكبرى — حي ثانٍ"
    return "مدينة المحلة الكبرى"

def rec_date(r):
    for k in ("last_reviewed","imported_at","data_extracted_at"):
        v=r.get(k)
        if v and len(str(v))>=10: return max(str(v)[:10], TEMPLATE_CHANGED)
    return TEMPLATE_CHANGED
def breadcrumb_ld(items):
    return {"@context":"https://schema.org","@type":"BreadcrumbList","itemListElement":[
      {"@type":"ListItem","position":i+1,"name":n,"item":BASE_URL+"/"+u} for i,(n,u) in enumerate(items)]}
def ld_script(obj):
    return '<script type="application/ld+json">'+json.dumps(obj,ensure_ascii=False).replace("</","<\\/")+'</script>'
SCHEMA_TYPES={"restaurants":"Restaurant","cafes":"CafeOrCoffeeShop","fast-food":"FastFoodRestaurant","pharmacies":"Pharmacy","hospitals":"Hospital","clinics":"MedicalClinic","dental":"Dentist","labs":"MedicalClinic","clothing":"ClothingStore","grocery":"GroceryStore","supermarket":"GroceryStore","car-repair":"AutoRepair","car-dealers":"AutoDealer","banks":"BankOrCreditUnion","libraries":"Library","wedding-halls":"EventVenue","government-offices":"GovernmentOffice","public-schools":"School","institutes":"EducationalOrganization","nurseries":"Preschool","lawyers":"LegalService","clubs":"SportsActivityLocation"}
# ---- /categories/ ----
counts = {}
for r in B: counts[r["category_slug"]] = counts.get(r["category_slug"], 0) + 1
cards = []
def _activity_count(n):
    if n == 1:
        return 'نشاط واحد'
    if n == 2:
        return 'نشاطان'
    if 3 <= n <= 10:
        return f'<b>{n}</b> أنشطة'
    return f'<b>{n}</b> نشاطاً'
for s in CATS:
    n = counts.get(s["slug"], 0)
    body = _activity_count(n) if n else "لا أنشطة بعد"
    cards.append(f'<div class="unit"><h3><a href="../category/{s["slug"]}/">{e(s["name_ar"])}</a></h3><p>{body}</p></div>')
page = head("دليل الأنشطة — القطاعات | دليل المحلة الكبرى", f"{len(B)} سجل نشاط في {sum(1 for s in CATS if counts.get(s['slug']))} قطاعاً من {len(CATS)} بمدينة المحلة الكبرى وقراها.", 1, "categories/")
page += '<section class="ph"><div class="wrap">' + crumbs([("الأنشطة", "categories/"), ("القطاعات", "")], 1)
page += f'<h1>دليل الأنشطة</h1><p>{len(B)} سجلاً لأنشطة مدينة المحلة الكبرى وقراها، تُراجع قبل النشر.</p></div></section>'
page += '<div class="wrap body"><div class="units">' + "".join(cards) + "</div>"
page += ('<h2 class="prose">بحث شائع في المحلة الكبرى</h2><ul class="vl">'
         '<li><a href="../category/food-restaurants/">مطاعم المحلة الكبرى</a></li>'
         '<li><a href="../category/health-medical/">عيادات وصيدليات المحلة الكبرى</a></li>'
         '<li><a href="../category/trade-shopping/">محلات وأرقام المحلة الكبرى</a></li>'
         '<li><a href="../category/industry-factories/">مصانع المحلة الكبرى</a></li>'
         '<li><a href="../browse/">ابحث بالاسم أو المنطقة في الدليل</a></li></ul></div>') + foot(1)
write("categories/index.html", page)

# ---- /category/<sector>/ ----
# Sector x area combos (SEO item 12): >=8 records only, computed from data.
COMBOS = sector_content.combos(B)
from collections import Counter as _AC
AREA_TOTALS = _AC(sector_content.area_key(r) for r in B)
urls = [{"url":"/categories/","lastmod":max([d for d in map(rec_date,B) if d],default=None)}]
for s in CATS:
    recs = [r for r in B if r["category_slug"] == s["slug"]]
    from collections import Counter as _C
    _areas=_C(area_label(r) for r in recs); _subs=_C(SUBNAMES.get(r["subcategory_slug"]) for r in recs if r.get("subcategory_slug"))
    _top="، ".join(f"{a} ({n})" for a,n in _areas.most_common(5))
    _subtxt="، ".join(x for x,_ in _subs.most_common(6))
    _intro=(f'يضم هذا القسم {len(recs)} نشاطاً مسجلاً في {s["name_ar"]} بمدينة المحلة الكبرى وقراها بمحافظة الغربية، '
            f'أكثرها في {_top}.' + (f' يشمل تصنيفات مثل {_subtxt}.' if _subtxt else '') +
            ' يظهر رقم الهاتف فقط عندما يكون منشوراً أو بموافقة صاحبه.') if recs else 'لا سجلات موثقة في هذا القطاع بعد.'
    _ctitle = (f'{s["name_ar"]} | دليل المحلة الكبرى' if "المحلة الكبرى" in s["name_ar"]
               else f'{s["name_ar"]} في المحلة الكبرى | دليل المحلة الكبرى')
    _cmeta = meta_desc(f'{s["name_ar"]} بمدينة المحلة الكبرى وقرى المركز بمحافظة الغربية: '
                       f'{len(recs)} نشاطاً مسجلاً في الدليل مع العناوين وأرقام الهواتف المنشورة '
                       f'وروابط التواصل' + (f'، ويشمل {_subtxt}' if _subtxt else '') + '.')
    p2 = head(_ctitle, _cmeta, 2, f'category/{s["slug"]}/', noindex=not recs)
    p2 += '<section class="ph"><div class="wrap">' + crumbs([("الأنشطة", "categories/"), (s["name_ar"], "")], 2)
    _ch1 = s["name_ar"] if "المحلة الكبرى" in s["name_ar"] else f'{s["name_ar"]} في المحلة الكبرى'
    p2 += f'<h1>{e(_ch1)}</h1><p>{e(_intro)}</p></div></section>'
    _faq = []
    if recs:
        # Item 8: unique >=250-word intro + real FAQ before the listing,
        # every number computed from the records at build time.
        _intro_html, _faq = sector_content.sector_intro_html(
            s["slug"], s["name_ar"], recs, len(B), VIL, SUBNAMES)
        p2 += _intro_html
        rows = "".join(
            f'<tr><td><a href="../../business/{r["id"]}/">{e(r["name_ar"])}</a></td>'
            f'<td>{e(SUBNAMES.get(r["subcategory_slug"],"—")) if r["subcategory_slug"] else "—"}</td>'
            f'<td>{e(area_label(r))}</td>'
            f'<td>{"✓" if r["contact"]["phone"] else "—"}</td></tr>' for r in recs)
        p2 += '<div class="wrap body"><div class="tblwrap"><table class="dt"><tr><td><b>النشاط</b></td><td><b>التصنيف</b></td><td><b>المنطقة</b></td><td><b>هاتف</b></td></tr>' + rows + "</table></div></div>"
        # Item 12: link down to this sector's area pages (>=8 records).
        _areas = sorted(
            ((kind, aid, rs) for (slug, kind, aid), rs in COMBOS.items() if slug == s["slug"]),
            key=lambda x: -len(x[2]))
        if _areas:
            _short = sector_content.SHORT.get(s["slug"], s["name_ar"])
            p2 += (f'<div class="wrap body"><h2 class="prose">{e(_short)} بحسب المنطقة</h2><ul class="vl">'
                   + "".join(
                       f'<li><a href="{aid}/">{e(sector_content.combo_title(s["slug"], s["name_ar"], kind, aid, VIL))}</a>'
                       f'<span class="seat">{len(rs)}</span></li>'
                       for kind, aid, rs in _areas)
                   + "</ul></div>")
        p2 += foot(2)
    else:
        p2 += '<div class="wrap body"><p>لا أنشطة مسجلة في هذا القطاع بعد. يمكنك إضافة نشاطك ليظهر هنا بعد المراجعة.</p></div>' + foot(2)
    if recs:
        _rel=[x for x in CATS if x["slug"]!=s["slug"] and counts.get(x["slug"])][:6]
        p2=p2.replace("</main>", '<div class="wrap body"><h2 class="prose">قطاعات ذات صلة</h2><ul class="vl">'+"".join(f'<li><a href="../{x["slug"]}/">{e(x["name_ar"])}</a></li>' for x in _rel)+'</ul></div></main>')
        _items=[{"@type":"ListItem","position":i+1,"name":r["name_ar"],"url":f"{BASE_URL}/business/{r['id']}/"} for i,r in enumerate(recs)]
        p2=p2.replace("</main>", ld_script(breadcrumb_ld([("الرئيسية",""),("الأنشطة","categories/"),(s["name_ar"],f'category/{s["slug"]}/')]))+ld_script({"@context":"https://schema.org","@type":"ItemList","name":s["name_ar"],"numberOfItems":len(recs),"itemListElement":_items[:50]})+(ld_script(sector_content.faq_ld(_faq)) if _faq else "")+"</main>")
        urls.append({"url":f'/category/{s["slug"]}/',"lastmod":max([d for d in map(rec_date,recs) if d],default=None)})
    write(f'category/{s["slug"]}/index.html', p2)

# ---- /category/<sector>/<area>/ (SEO item 12: sector x district/village) ----
for (slug, kind, aid), recs in sorted(COMBOS.items()):
    s = next(x for x in CATS if x["slug"] == slug)
    _h1 = sector_content.combo_title(slug, s["name_ar"], kind, aid, VIL)
    _desc = sector_content.combo_description(
        slug, s["name_ar"], kind, aid, recs, counts.get(slug, 0),
        AREA_TOTALS.get((kind, aid), 0), VIL, SUBNAMES)
    _area_href = f"../../../district/{aid}/" if kind == "district" else f"../../../village/{aid}/"
    _area_name = sector_content.area_label(kind, aid, VIL)
    p4 = head(f"{_h1} | دليل المحلة الكبرى", meta_desc(_desc), 3, f"category/{slug}/{aid}/")
    p4 += '<section class="ph"><div class="wrap">' + crumbs(
        [("الأنشطة", "categories/"), (s["name_ar"], f"category/{slug}/"), (_h1, "")], 3)
    p4 += f'<h1>{e(_h1)}</h1><p class="combo-desc">{e(_desc)}</p></div></section>'
    rows = "".join(
        f'<tr><td><a href="../../../business/{r["id"]}/">{e(r["name_ar"])}</a></td>'
        f'<td>{e(SUBNAMES.get(r["subcategory_slug"],"—")) if r["subcategory_slug"] else "—"}</td>'
        f'<td>{e(area_label(r))}</td>'
        f'<td>{"✓" if r["contact"]["phone"] else "—"}</td></tr>' for r in recs)
    p4 += ('<div class="wrap body"><div class="tblwrap"><table class="dt">'
           '<tr><td><b>النشاط</b></td><td><b>التصنيف</b></td><td><b>المنطقة</b></td><td><b>هاتف</b></td></tr>'
           + rows + "</table></div>")
    p4 += (f'<h2 class="prose">روابط ذات صلة</h2><ul class="vl">'
           f'<li><a href="../">كل {e(s["name_ar"])} في المحلة الكبرى ومركزها</a></li>'
           f'<li><a href="{_area_href}">كل أنشطة وخدمات {e(_area_name)}</a></li>'
           f'</ul></div>')
    _items = [{"@type": "ListItem", "position": i + 1, "name": r["name_ar"],
               "url": f"{BASE_URL}/business/{r['id']}/"} for i, r in enumerate(recs)]
    p4 += ld_script(breadcrumb_ld([("الرئيسية", ""), ("الأنشطة", "categories/"),
                                    (s["name_ar"], f"category/{slug}/"), (_h1, f"category/{slug}/{aid}/")]))
    p4 += ld_script({"@context": "https://schema.org", "@type": "ItemList", "name": _h1,
                     "numberOfItems": len(recs), "itemListElement": _items[:50]})
    p4 += foot(3)
    write(f"category/{slug}/{aid}/index.html", p4)
    urls.append({"url": f"/category/{slug}/{aid}/",
                 "lastmod": max([d for d in map(rec_date, recs) if d], default=None)})
print("sector x area pages:", len(COMBOS))

# ---- /business/<id>/ ----
from collections import Counter as _BC
_TITLEKEYS=_BC((r["name_ar"],area_label(r)) for r in B)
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
    _spec = public_specialty(r.get("specialty"))
    kvrow("التخصص", e(_spec) if _spec else None)
    if loc["area_type"] == "village" and loc["village_id"] and loc["village_id"] in VIL:
        kvrow("المنطقة", f'<a href="../../village/{loc["village_id"]}/">{e(VIL[loc["village_id"]]["name_ar"])}</a>')
    elif loc.get("district_id") in ("n001", "n002"):
        _dn = "حي أول" if loc["district_id"] == "n001" else "حي ثانٍ"
        kvrow("المنطقة", f'<a href="../../district/{loc["district_id"]}/">المحلة الكبرى — {_dn}</a>')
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
    # Display cleanup only (stored data untouched): drop a website that
    # merely duplicates the Facebook page, and known junk destinations
    # (adult telegram channel, generic yahoo.com) that are not the
    # business's own site. Google Maps links stay: Yusuf directed them
    # as the contact route for records with no phone/Facebook.
    _fb = safe_url(contact.get("facebook"))
    if website and _fb and website.rstrip("/") == _fb.rstrip("/"):
        website = None
    if website and urlparse(website).netloc.lower() in ("yahoo.com", "www.yahoo.com"):
        website = None
    if website and "t.me/xvideo" in website.lower():
        website = None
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
    _area=area_label(r); _kind=_spec or SUBNAMES.get(r.get("subcategory_slug")) or SECTORNAMES.get(r["category_slug"],"")
    _addr=loc.get("address_text") or " — ".join(x for x in (loc.get("neighborhood"),loc.get("street")) if x)
    _desc=public_description(r.get("description"))
    _meta=meta_desc((_desc + " " if _desc and len(_desc) < 100 else "") +
      (_desc if _desc and len(_desc) >= 100 else
       f'{r["name_ar"]} — {_kind} في {_area}، مركز المحلة الكبرى، محافظة الغربية.'
       + (f' العنوان: {_addr}.' if _addr else '')
       + (' رقم الهاتف منشور في الصفحة.' if contact.get("phone") else ' تصفح بيانات التواصل المنشورة والأنشطة المشابهة في المنطقة.')))
    _dis=f' ({_addr})' if (_TITLEKEYS[(r["name_ar"],_area)]>1 and _addr) else (f' ({r["id"]})' if _TITLEKEYS[(r["name_ar"],_area)]>1 else '')
    _img=activity_image(r)
    _bmain = r["name_ar"] if "المحلة" in r["name_ar"] else f'{r["name_ar"]} في {_area}'
    p3 = head(f'{_bmain}{_dis} – {_kind} | دليل المحلة الكبرى', _meta, 2, f'business/{r["id"]}/', image=_img)
    p3 += '<section class="ph"><div class="wrap">' + crumbs([("الأنشطة", "categories/"), (SECTORNAMES.get(r["category_slug"],""), f'category/{r["category_slug"]}/'), (r["name_ar"], "")], 2)
    # No auto intro paragraph (Yusuf, 2026-12-30): _meta stays in <head>
    # for SEO/share only; the visible description is the admin-approved
    # «نبذة عن النشاط» section below, shown only when _desc exists.
    p3 += f'<h1>{e(r["name_ar"])}</h1></div></section>'
    p3 += '<div class="wrap body">'
    if _img:
        p3 += f'<figure class="biz-figure"><img class="biz-img" src="{e(_img, quote=True)}" alt="{e(r["name_ar"], quote=True)}" loading="lazy"></figure>'
    if _desc:
        paras = "".join(f"<p>{e(par)}</p>" for par in _desc.split("\n") if par.strip())
        p3 += f'<section class="biz-desc"><h2>نبذة عن النشاط</h2>{paras}</section>'
    p3 += f'<div class="tblwrap"><table class="dt">{"".join(kv_rows)}</table></div>'
    # Owner self-completion (Yusuf, 2027-01-02): no outreach to owners;
    # the owner who lands here can send missing data via /contact/,
    # which reads activity/name from the query and prefills the email.
    _cq = f'../../contact/?activity={quote(r["id"])}&amp;name={quote(r["name_ar"])}'
    p3 += ('<section class="prose owner-complete"><h2>صاحب النشاط؟</h2>'
           '<p>بياناتك ناقصة؟ ابعتلنا مواعيد العمل أو صورة أو منيو أو أي تصحيح، '
           'وهنراجعه قبل النشر.</p>'
           f'<p><a class="btn pri" href="{_cq}">بياناتك ناقصة؟ كملها</a></p></section>')
    same_as = [u for u in (website, facebook) if u]
    ld = {"@context": "https://schema.org", "@type": SCHEMA_TYPES.get(r.get("subcategory_slug"),"LocalBusiness"),
          "name": r["name_ar"], "url": f"{BASE_URL}/business/{r['id']}/"}
    if contact.get("phone"):
        ld["telephone"] = contact["phone"]
    if _desc:
        ld["description"] = _desc
    if _img:
        ld["image"] = _img
    if loc.get("address_text"):
        ld["address"] = {"@type": "PostalAddress", "streetAddress": loc["address_text"],
                         "addressLocality": "المحلة الكبرى", "addressCountry": "EG"}
    if same_as:
        ld["sameAs"] = same_as
    if loc.get("coordinates"):
        ld["geo"]={"@type":"GeoCoordinates","latitude":loc["coordinates"]["lat"],"longitude":loc["coordinates"]["lon"]}
    ld["areaServed"]={"@type":"AdministrativeArea","name":_area + "، محافظة الغربية، مصر"}
    _oh=opening_hours_schema(r.get("working_hours"))
    if _oh:
        ld["openingHours"]=_oh
    if r.get("price_range"):
        ld["priceRange"]=str(r["price_range"])
    ld.setdefault("address",{"@type":"PostalAddress","addressLocality":_area,"addressRegion":"الغربية","addressCountry":"EG"})
    if _desc: ld["description"]=_desc
    p3 += ('<script type="application/ld+json">'
           + json.dumps(ld, ensure_ascii=False).replace("</", "<\\/")
           + '</script>')
    _ak = sector_content.area_key(r)
    if _ak[0] in ("district", "village") and (r["category_slug"], _ak[0], _ak[1]) in COMBOS:
        _ct = sector_content.combo_title(r["category_slug"], SECTORNAMES.get(r["category_slug"], ""), _ak[0], _ak[1], VIL)
        p3 += (f'<h2 class="prose">في منطقتك</h2><ul class="vl"><li>'
               f'<a href="../../category/{r["category_slug"]}/{_ak[1]}/">{e(_ct)}</a></li></ul>')
    _sim=[x for x in B if x["id"]!=r["id"] and x["category_slug"]==r["category_slug"] and area_label(x)==_area][:6]
    if _sim:
        p3 += f'<h2 class="prose">أنشطة مشابهة في {e(_area)}</h2><ul class="vl">'+"".join(f'<li><a href="../{x["id"]}/">{e(x["name_ar"])}</a></li>' for x in _sim)+'</ul>'
    p3 += ld_script(breadcrumb_ld([("الرئيسية",""),("الأنشطة","categories/"),(SECTORNAMES.get(r["category_slug"],""),f'category/{r["category_slug"]}/'),(r["name_ar"],f'business/{r["id"]}/')]))
    p3 += '</div>' + foot(2)
    write(f'business/{r["id"]}/index.html', p3)
    urls.append({"url":f'/business/{r["id"]}/',"lastmod":rec_date(r)})

json.dump(urls, open(os.path.join(ROOT,"data/businesses/directory_urls.json"),"w",encoding="utf-8"), ensure_ascii=False)
print("directory pages:", len(urls), "| businesses:", len(B))
