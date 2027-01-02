# -*- coding: utf-8 -*-
"""Build geographic pages: /villages/, /village/<id>/, /local-units/, /local-unit/<id>/, /hamlets/, /district/<id>/.
Real pages only, from verified data; every record shows status + sources + dates.
URLs use stable record IDs (v001/u001/h001) — robust against Arabic-slug collisions."""
import json, os, html, re

from brand_identity import brand_html
import build_blog
import sector_content

ROOT = os.environ.get("SITE_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TODAY = "2026-12-09"
TEMPLATE_CHANGED = "2027-01-02"  # honest-lastmod floor, see build_directory
def _cairo_year():
    try:
        from datetime import datetime as _d
        from zoneinfo import ZoneInfo as _z
        return _d.now(_z("Africa/Cairo")).year
    except Exception:
        from datetime import datetime as _d
        return _d.now().year

BASE_URL = "https://www.daleelelmahalla.com"

def load(p):
    return json.load(open(os.path.join(ROOT, p), encoding="utf-8"))["records"]

units = load("data/geography/local-units.json")
villages = load("data/geography/villages.json")
hamlets = load("data/geography/hamlets.json")
districts = load("data/geography/neighborhoods.json")
biz_path = os.path.join(ROOT, "data/businesses/records.json")
biz = json.load(open(biz_path, encoding="utf-8"))["records"] if os.path.exists(biz_path) else []
BIZ_BY_VILLAGE = {}
BIZ_BY_DISTRICT = {}
for r in biz:
    vid = r["location"].get("village_id")
    if vid: BIZ_BY_VILLAGE.setdefault(vid, []).append(r)
    # District pages list city activities already assigned to that district;
    # village records keep their village page even if a district_id is present.
    if r["location"].get("area_type") == "city" and r["location"].get("district_id"):
        BIZ_BY_DISTRICT.setdefault(r["location"]["district_id"], []).append(r)
e = html.escape
# Sector x area pages (SEO item 12, >=8 records) built by build_directory.py;
# same computation here so district/village pages link to exactly those pages.
COMBOS = sector_content.combos(biz)
CAT_NAMES = {c["slug"]: c["name_ar"] for c in load("data/categories/categories.json")}
def sector_area_links(kind, aid, depth, records=()):
    """Sector links for an area page (village/district).

    Every sector actually present in the area gets one link: to its
    sector x area page when that page exists (COMBOS, >=8 records),
    otherwise to the sector page itself. Before this, areas whose
    sectors all fell under the combo threshold (e.g. a village with
    12 activities spread over 8 sectors) had no sector links at all.
    The badge is the sector's record count inside this area.
    """
    base = "../" * depth
    counts = {}
    for r in records:
        slug = r.get("category_slug")
        if slug:
            counts[slug] = counts.get(slug, 0) + 1
    if not counts:  # fall back to combo pages only (no records passed)
        counts = {slug: len(rs) for (slug, k, a), rs in COMBOS.items()
                  if k == kind and a == aid}
    if not counts:
        return ""
    lis = ""
    for slug, n in sorted(counts.items(), key=lambda x: (-x[1], x[0])):
        if (slug, kind, aid) in COMBOS:
            href = f"{base}category/{slug}/{aid}/"
            label = sector_content.combo_title(
                slug, CAT_NAMES.get(slug, slug), kind, aid, V)
        else:
            href = f"{base}category/{slug}/"
            label = CAT_NAMES.get(slug, slug)
        lis += (f'<li><a href="{href}">{e(label)}</a>'
                f'<span class="seat">{n}</span></li>')
    return f'<h2 class="prose">القطاعات في هذه المنطقة</h2><ul class="vl">{lis}</ul>'
U = {u["id"]: u for u in units}
UBYNAME = {u["name_ar"]: u for u in units}
V = {v["id"]: v for v in villages}

BADGE = {"verified_official": '<span class="badge v">مؤكد رسمياً</span>',
         "reported_secondary": '<span class="badge s">بيانات ثانوية قيد التحقق</span>'}
STATUS_TXT = {"verified_official": "مؤكد رسمياً", "reported_secondary": "بيانات ثانوية قيد التحقق"}

PEND = '<span class="pend">قيد التحقق</span>'
def mark(status):
    return ""

LEGEND = ('<p class="legend">ما عليه علامة <span class="pend">قيد التحقق</span> '
          'لم يُؤكد بعد.</p>')

def head(title, desc, depth, path="", noindex=False):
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
<meta property="og:image" content="{BASE_URL}/assets/images/og-ar.png">
{canon}
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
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
<footer class="ftr"><div class="wrap"><p><a href="{base}about/">عن الدليل</a> · <a href="{base}blog/">المقالات</a> · <a href="{base}contact/">تواصل معنا</a> · <a href="mailto:info@daleelelmahalla.com"><span dir="ltr">info@daleelelmahalla.com</span></a></p><div class="base"><span>© {_cairo_year()} دليل المحلة الكبرى</span></div></div></footer>
<script src="{base}assets/js/main.js" defer></script>
</body></html>
"""

def crumbs(items, depth):
    base = "../" * depth
    lis = [f'<li><a href="{base}">الرئيسية</a></li>']
    for label, href in items[:-1]:
        lis.append(f'<li><a href="{base}{href}">{e(label)}</a></li>')
    lis.append(f"<li>{e(items[-1][0])}</li>")
    return '<ol class="crumbs">' + "".join(lis) + "</ol>"

def kv(rows):
    body = "".join(f"<tr><td>{k}</td><td>{v}</td></tr>" for k, v in rows if v)
    return f'<div class="tblwrap"><table class="dt">{body}</table></div>'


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

def item_list(name, recs):
    return {"@context": "https://schema.org", "@type": "ItemList", "name": name,
            "numberOfItems": len(recs),
            "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": r["name_ar"],
                                 "url": f"{BASE_URL}/business/{r['id']}/"} for i, r in enumerate(recs[:50])]}

written = []
def sitemap_entries():
    """Generated from the same written-pages list as the pages themselves, so
    every village page (58, incl. ones with no activities yet) is included.
    Honest lastmod: village from its newest record; static/empty pages omit
    lastmod. Only noindex pages (/browse/, /favorites/) are excluded."""
    _recs=load("data/businesses/records.json") if os.path.exists(biz_path) else []
    _newest=max([str(r.get("last_reviewed"))[:10] for r in _recs if r.get("last_reviewed")],default=TEMPLATE_CHANGED)
    _floor=max(_newest,TEMPLATE_CHANGED)
    entries=[{"url":"/","lastmod":_floor}]
    for w in written:
        u="/"+w.replace("index.html","")
        if u in ("/browse/", "/favorites/", "/blog/suggest/"): continue  # noindex pages never enter the sitemap
        if u.startswith("/village/"):
            vid=u.split("/")[2]; recs=BIZ_BY_VILLAGE.get(vid,[])
            dates=[str(r.get(k))[:10] for r in recs for k in ("last_reviewed","imported_at") if r.get(k)]
            entries.append({"url":u,"lastmod":max(max(dates),TEMPLATE_CHANGED) if dates else TEMPLATE_CHANGED})
        elif u.startswith(("/district/","/about/","/categories/")):
            entries.append({"url":u,"lastmod":_floor})
        else:
            entries.append({"url":u,"lastmod":None})
    du=os.path.join(ROOT,"data/businesses/directory_urls.json")
    if os.path.exists(du):
        for it in json.load(open(du,encoding="utf-8")):
            entries.append(it if isinstance(it,dict) else {"url":it,"lastmod":None})
    try:
        entries.append({"url":"/blog/","lastmod":None})
        for bp in build_blog.load_local():
            if bp.get("status","published")=="published": entries.append({"url":"/blog/"+bp["slug"]+"/","lastmod":str(bp.get("updated_at") or bp.get("published_at") or "")[:10] or None})
    except Exception: pass
    seen={};
    for en in entries: seen[en["url"]]=en
    return [seen[k] for k in sorted(seen)]
def write_sitemap():
    xml=['<?xml version="1.0" encoding="UTF-8"?>','<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for en in sitemap_entries():
        lm=f'<lastmod>{en["lastmod"]}</lastmod>' if en.get("lastmod") else ''
        xml.append(f'  <url><loc>{BASE_URL}{en["url"]}</loc>{lm}</url>')
    xml.append("</urlset>")
    open(os.path.join(ROOT,"sitemap.xml"),"w",encoding="utf-8").write("\n".join(xml)+"\n")
def write(rel, content):
    p = os.path.join(ROOT, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, "w", encoding="utf-8").write(brand_html(content, rel))
    written.append(rel)

# ---------- /villages/ index ----------
groups = {}
for v in sorted(villages, key=lambda r: (r["type"] != "main_village", r["name_ar"])):
    groups.setdefault(v.get("local_unit") or "", []).append(v)
order = [u["name_ar"] for u in sorted(units, key=lambda x: x["id"])]
if "" in groups: order.append("")
jump = "".join(f'<a href="#u-{UBYNAME[n]["id"]}">{e(n)}</a>' for n in order if n in UBYNAME)
secs = []
for n in order:
    vs = groups.get(n)
    if not vs: continue
    urec = UBYNAME.get(n)
    title = (f'<a href="../local-unit/{urec["id"]}/">وحدة {e(n)}</a>' if urec else "قرى غير مسندة لوحدة")
    lis = "".join(
        f'<li><a href="../village/{v["id"]}/">{e(v["name_ar"])}</a>{mark(v["verification_status"])}</li>' for v in vs)
    secs.append(f'<section class="vgroup" id="u-{urec["id"] if urec else "none"}"><h2>{title} <small>{len(vs)}</small></h2><ul class="vl">{lis}</ul></section>')
nver = sum(1 for v in villages if v["verification_status"] == "verified_official")
write("villages/index.html", head("قرى مركز المحلة الكبرى | دليل المحلة الكبرى",
    meta_desc(f"قرى مركز المحلة الكبرى بمحافظة الغربية: {len(villages)} قرية مسماة في {len(units)} وحدة محلية، مع أنشطة وخدمات كل قرية وعزبها التابعة وروابط صفحاتها في الدليل."), 1, "villages/") +
    '<section class="ph"><div class="wrap">' + crumbs([("القرى", "villages/"), ("كل القرى", "")], 1) +
    f'<h1>قرى مركز المحلة الكبرى</h1><p>{len(villages)} قرية مسماة، مرتبة حسب الوحدة المحلية، ولكل قرية صفحة بأنشطتها وخدماتها وعزبها التابعة.</p></div></section>' +
    '<div class="wrap body">' + f'<nav class="jump" aria-label="الانتقال إلى وحدة">{jump}</nav>' + "".join(secs) + "</div>" + foot(1))

# ---------- /village/<id>/ ----------
for v in villages:
    unit_name = v.get("local_unit")
    u = UBYNAME.get(unit_name)
    hs = [h for h in hamlets if h.get("parent_village") == v["name_ar"]]
    sibs = [x for x in villages if x.get("local_unit") == unit_name and x["id"] != v["id"]]
    coords = v.get("coordinates")
    ld = {"@context": "https://schema.org", "@type": "Place", "name": v["name_ar"],
          "containedInPlace": {"@type": "AdministrativeArea", "name": (unit_name or "") + "، مركز المحلة الكبرى، الغربية"}}
    if coords:
        ld["geo"] = {"@type": "GeoCoordinates", "latitude": coords["lat"], "longitude": coords["lon"]}
    _vb=BIZ_BY_VILLAGE.get(v["id"],[])
    from collections import Counter as _VC
    _cats=json.load(open(os.path.join(ROOT,"data/categories/categories.json"),encoding="utf-8"))["records"]
    _cn={c["slug"]:c["name_ar"] for c in _cats}; _cc=_VC(r["category_slug"] for r in _vb)
    _ctxt="، ".join(f"{_cn.get(k,k)} ({n})" for k,n in _cc.most_common(5))
    _vintro=(f'{v["name_ar"]} قرية تابعة لوحدة {unit_name or "غير مسندة"} بمركز المحلة الكبرى، محافظة الغربية. '
             f'يضم الدليل {len(_vb)} نشاطاً مسجلاً فيها' + (f'، منها {_ctxt}' if _ctxt else '') +
             f'، و{len(hs)} عزبة تابعة.') if _vb else (
             f'{v["name_ar"]} قرية تابعة لوحدة {unit_name or "غير مسندة"} بمركز المحلة الكبرى، محافظة الغربية. '
             f'تضم {len(hs)} عزبة تابعة، ولم تُسجل فيها أنشطة في الدليل بعد، ويمكنك إضافة نشاطك ليظهر هنا بعد المراجعة.')
    _vtitle=(f'أنشطة وخدمات {v["name_ar"]} | دليل المحلة الكبرى' if "المحلة" in v["name_ar"]
             else f'أنشطة وخدمات {v["name_ar"]} – مركز المحلة الكبرى | دليل المحلة الكبرى') if _vb else \
            f'{v["name_ar"]} – قرية بمركز المحلة الكبرى | دليل المحلة الكبرى'
    _vmeta=meta_desc(
        f'{v["name_ar"]} بمركز المحلة الكبرى، محافظة الغربية: {len(_vb)} نشاطاً مسجلاً في الدليل '
        f'مع العناوين وأرقام الهواتف المنشورة وروابط التواصل والخدمات المحلية في القرية وعزبها التابعة.'
        if _vb else
        f'{v["name_ar"]} قرية بمركز المحلة الكبرى، محافظة الغربية، تابعة لوحدة {unit_name or "غير مسندة"} '
        f'وتضم {len(hs)} عزبة تابعة. تصفح قرى الوحدة وأضف نشاطك ليظهر في الدليل بعد المراجعة.')
    page = head(_vtitle, _vmeta, 2, f'village/{v["id"]}/')
    page += '<section class="ph"><div class="wrap">' + crumbs([("القرى", "villages/"), (v["name_ar"], "")], 2)
    page += f'<h1>{e(v["name_ar"])}</h1><p>{e(_vintro)}</p></div></section>'
    page += '<div class="wrap body"><div class="two"><div>' + kv([
        ("النوع", {"main_village": "قرية رئيسية (مقر وحدة محلية)", "dependent_village": "قرية تابعة", "village": "قرية"}.get(v["type"])),
        ("الوحدة المحلية", f'<a href="../../local-unit/{u["id"]}/">{e(unit_name)}</a>' if u else (e(unit_name) if unit_name else None)),
        ("المركز", "المحلة الكبرى"), ("المحافظة", "الغربية"),
    ]) + "</div><div>"
    if hs:
        page += f'<h2 class="prose">العزب التابعة ({len(hs)})</h2><ul class="vl">' + "".join(
            f'<li><span>{e(h["name_ar"])}</span></li>' for h in hs) + "</ul>"
    if sibs:
        page += f'<h2 class="prose">قرى نفس الوحدة ({len(sibs)})</h2><ul class="vl">' + "".join(
            f'<li><a href="../../village/{s["id"]}/">{e(s["name_ar"])}</a>{mark(s["verification_status"])}</li>' for s in sibs) + "</ul>"
    vb = BIZ_BY_VILLAGE.get(v["id"], [])
    if vb:
        page += f'<h2 class="prose">أنشطة مسجلة في {e(v["name_ar"])} ({len(vb)})</h2><ul class="vl one">' + "".join(
            f'<li><a href="../../business/{r["id"]}/">{e(r["name_ar"])}</a></li>' for r in vb) + "</ul>"
        page += ''
    page += sector_area_links("village", v["id"], 2, vb)
    _bcld={"@context":"https://schema.org","@type":"BreadcrumbList","itemListElement":[{"@type":"ListItem","position":1,"name":"الرئيسية","item":BASE_URL+"/"},{"@type":"ListItem","position":2,"name":"القرى","item":BASE_URL+"/villages/"},{"@type":"ListItem","position":3,"name":v["name_ar"],"item":f'{BASE_URL}/village/{v["id"]}/'}]}
    _ild = (f'<script type="application/ld+json">{json.dumps(item_list("أنشطة " + v["name_ar"], vb), ensure_ascii=False)}</script>' if vb else "")
    page += f'</div></div></div><script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script><script type="application/ld+json">{json.dumps(_bcld, ensure_ascii=False)}</script>' + _ild + foot(2)
    write(f'village/{v["id"]}/index.html', page)


# ---------- /district/<id>/ (حي أول / حي ثانٍ) ----------
for d in districts:
    db = sorted(BIZ_BY_DISTRICT.get(d["id"], []), key=lambda r: r["name_ar"])
    from collections import Counter as _DC
    _cats=json.load(open(os.path.join(ROOT,"data/categories/categories.json"),encoding="utf-8"))["records"]
    _cn={c["slug"]:c["name_ar"] for c in _cats}; _cc=_DC(r["category_slug"] for r in db)
    _ctxt="، ".join(f"{_cn.get(k,k)} ({n})" for k,n in _cc.most_common(5))
    _dintro=(f'{d["name_ar"]} أحد حيي مدينة المحلة الكبرى، مركز المحلة الكبرى، محافظة الغربية. '
             f'يضم الدليل {len(db)} نشاطاً مسجلاً فيه' + (f'، منها {_ctxt}' if _ctxt else '') + '.')
    _dtitle=(f'أنشطة وخدمات {d["name_ar"]} | دليل المحلة الكبرى' if "المحلة" in d["name_ar"]
             else f'أنشطة وخدمات {d["name_ar"]} – مدينة المحلة الكبرى | دليل المحلة الكبرى')
    _dmeta=meta_desc(f'{d["name_ar"]} بمدينة المحلة الكبرى، محافظة الغربية: {len(db)} نشاطاً مسجلاً في الدليل'
                     + (f'، منها {_ctxt}' if _ctxt else '') +
                     '. تصفح العناوين وأرقام الهواتف المنشورة وروابط التواصل والخدمات المحلية.')
    page = head(_dtitle, _dmeta, 2, f'district/{d["id"]}/', noindex=not db)
    page += '<section class="ph"><div class="wrap">' + crumbs([("المدينة", ""), (d["name_ar"], "")], 2)
    page += f'<h1>{e(d["name_ar"])}</h1><p>{e(_dintro)}</p></div></section>'
    page += '<div class="wrap body"><div class="two"><div>' + kv([
        ("النوع", "حي"),
        ("المدينة", "المحلة الكبرى"),
        ("المركز", "المحلة الكبرى"), ("المحافظة", "الغربية"),
    ]) + "</div><div>"
    _other = [x for x in districts if x["id"] != d["id"]]
    if _other:
        page += '<h2 class="prose">الحي الآخر</h2><ul class="vl">' + "".join(
            f'<li><a href="../../district/{o["id"]}/">{e(o["name_ar"])}</a></li>' for o in _other) + "</ul>"
    if db:
        page += f'<h2 class="prose">أنشطة مسجلة في {e(d["name_ar"])} ({len(db)})</h2><ul class="vl one">' + "".join(
            f'<li><a href="../../business/{r["id"]}/">{e(r["name_ar"])}</a></li>' for r in db) + "</ul>"
    page += sector_area_links("district", d["id"], 2, db)
    _bcld={"@context":"https://schema.org","@type":"BreadcrumbList","itemListElement":[{"@type":"ListItem","position":1,"name":"الرئيسية","item":BASE_URL+"/"},{"@type":"ListItem","position":2,"name":d["name_ar"],"item":f'{BASE_URL}/district/{d["id"]}/'}]}
    _ild = (f'<script type="application/ld+json">{json.dumps(item_list("أنشطة " + d["name_ar"], db), ensure_ascii=False)}</script>' if db else "")
    page += f'</div></div></div><script type="application/ld+json">{json.dumps(_bcld, ensure_ascii=False)}</script>' + _ild + foot(2)
    write(f'district/{d["id"]}/index.html', page)

# ---------- /local-units/ + /local-unit/<id>/ ----------
def unit_row(u):
    nv = sum(1 for v in villages if v.get("local_unit")==u["name_ar"])
    nh = sum(1 for h in hamlets if h.get("local_unit")==u["name_ar"])
    meta = f'{nv} قرية' + (f' · {nh} عزبة' if nh else '')
    return (f'<li><a class="urow" href="../local-unit/{u["id"]}/"><span class="un">{e(u["name_ar"])}{mark(u["verification_status"])}</span>'
            f'<span class="um">{meta}</span></a></li>')
ulist = "".join(unit_row(u) for u in sorted(units, key=lambda x: x["id"]))
write("local-units/index.html", head("الوحدات المحلية — مركز المحلة الكبرى", "16 وحدة محلية بقراها وعزبها.", 1, "local-units/") +
    '<section class="ph"><div class="wrap">' + crumbs([("الوحدات المحلية", "local-units/"), ("كل الوحدات", "")], 1) +
    f'<h1>الوحدات المحلية ({len(units)})</h1><p>16 وحدة محلية في مركز المحلة الكبرى.</p></div></section>' +
    '<div class="wrap body">' + '<ul class="ulist">' + ulist + "</ul></div>" + foot(1))

for u in units:
    vs = [v for v in villages if v.get("local_unit") == u["name_ar"]]
    hs = [h for h in hamlets if h.get("local_unit") == u["name_ar"]]
    page = head(f'الوحدة المحلية {u["name_ar"]} | مركز المحلة الكبرى', f'قرى وعزب الوحدة المحلية {u["name_ar"]}.', 2, f'local-unit/{u["id"]}/')
    page += '<section class="ph"><div class="wrap">' + crumbs([("الوحدات المحلية", "local-units/"), (u["name_ar"], "")], 2)
    page += f'<h1>الوحدة المحلية {e(u["name_ar"])}</h1></div></section>'
    page += '<div class="wrap body">' + kv([
        ("عدد القرى المسماة", str(len(vs))), ("العزب", str(len(hs)))])
    page += f'<h2 class="prose">القرى ({len(vs)})</h2><ul class="vl">' + "".join(
        f'<li><a href="../../village/{v["id"]}/">{e(v["name_ar"])}</a>' + ('<span class="seat">المقر</span>' if v["type"]=="main_village" else "") + f'{mark(v["verification_status"])}</li>' for v in vs) + "</ul>"
    if hs:
        page += f'<h2 class="prose">العزب ({len(hs)})</h2><ul class="vl">' + "".join(
            f'<li><span>{e(h["name_ar"])}</span>' + (f'<span class="seat">{e(h["parent_village"])}</span>' if h.get("parent_village") else "") + '</li>' for h in hs) + "</ul>"
    ub = [r for v in vs for r in BIZ_BY_VILLAGE.get(v["id"], [])]
    if ub:
        page += (f'<h2 class="prose">أنشطة وخدمات في قرى الوحدة ({len(ub)})</h2>'
                 f'<p>أنشطة مسجلة في قرى الوحدة المحلية {e(u["name_ar"])} بمركز المحلة الكبرى، '
                 f'منها محلات وخدمات وعيادات وورش. اختر نشاطاً لعرض عنوانه وبيانات التواصل المنشورة، '
                 f'أو افتح صفحة قريته لعرض أنشطتها كاملة.</p><ul class="vl one">' + "".join(
            f'<li><a href="../../business/{r["id"]}/">{e(r["name_ar"])}</a></li>'
            for r in ub[:50]) + "</ul>")
        if len(ub) > 50:
            page += f'<p>يُعرض أول 50 نشاطاً من {len(ub)}؛ بقية الأنشطة في صفحات قراها أعلاه.</p>'
    page += '</div>' + foot(2)
    write(f'local-unit/{u["id"]}/index.html', page)

# ---------- /hamlets/ ----------
hrows = "".join(
    f'<tr><td>{e(h["name_ar"])}</td><td>{e(h.get("parent_village") or "—")}</td><td>{e(h.get("local_unit") or "—")}</td></tr>'
    for h in hamlets)
write("hamlets/index.html", head("العزب — مركز المحلة الكبرى",
    f"{len(hamlets)} عزبة في مركز المحلة الكبرى وقراها.", 1, "hamlets/") +
    '<section class="ph"><div class="wrap">' + crumbs([("العزب", "hamlets/"), ("كل العزب", "")], 1) +
    f'<h1>العزب ({len(hamlets)})</h1><p>عزب مركز المحلة الكبرى، بالقرية الأم والوحدة المحلية لكل عزبة.</p></div></section>' +
    '<div class="wrap body"><div class="tblwrap"><table class="dt"><tr><td><b>العزبة</b></td><td><b>القرية الأم</b></td><td><b>الوحدة</b></td></tr>' + hrows + "</table></div></div>" + foot(1))

write_sitemap()
print(json.dumps({"pages": len(written)+1}, ensure_ascii=False))

# ---------- /map/ dedicated page ----------
city = load("data/geography/city.json")[0]
mmap = [v for v in villages if v.get("coordinates")]
markers = [{"id": v["id"], "name": v["name_ar"], "lat": v["coordinates"]["lat"], "lon": v["coordinates"]["lon"],
            "unit": v.get("local_unit"), "status": v["verification_status"]} for v in mmap]
unit_opts = "".join(f'<option value="{e(u["name_ar"])}">{e(u["name_ar"])}</option>' for u in sorted(units, key=lambda x: x["id"]))
map_page = head("الخريطة التفاعلية — قرى مركز المحلة الكبرى",
    "استكشف مواقع القرى والأنشطة على الخريطة.", 1, "map/")
map_page += '<section class="ph"><div class="wrap">' + crumbs([("الخريطة", "map/"), ("خريطة القرى", "")], 1)
map_page += '<h1>الخريطة التفاعلية</h1><p>استكشف مواقع القرى والأنشطة على الخريطة.</p></div></section>'
map_page += f'''<div class="wrap body">
<div style="display:flex;gap:10px;flex-wrap:wrap;margin-bottom:12px">
<div style="min-width:220px;flex:1"><label for="f-q">بحث باسم القرية</label><input id="f-q" type="search" autocomplete="off" placeholder="اكتب اسم القرية…"></div>
<div style="min-width:220px"><label for="f-unit">الوحدة المحلية</label><select id="f-unit" data-combobox><option value="">كل الوحدات</option>{unit_opts}</select></div>
<div style="align-self:end"><button type="button" class="btn ghost" id="f-reset">إعادة ضبط</button></div>
</div>
<p class="sub" id="f-count" role="status" aria-live="polite"></p>
<div id="map" style="height:560px" role="application" aria-label="خريطة قرى مركز المحلة الكبرى"></div>
</div>
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" integrity="sha256-p4NxAoJBhIIN+hmNHrzRCf9tD/miZyoHS5obTRR9BMY=" crossorigin="">
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js" integrity="sha256-20nQCchB9co0qIjJZRGuk2/Z9VM+kNiyxNV1lvTlZBo=" crossorigin="" defer></script>
<script>
window.addEventListener("load", function () {{
  if (!window.L) return;
  var data = {json.dumps(markers, ensure_ascii=False)};
  var ST = {{verified_official: "مؤكد رسمياً", reported_secondary: "بيانات ثانوية قيد التحقق"}};
  function norm(s) {{ return (s || "").replace(/[ً-ْٰ]/g, "").replace(/[أإآ]/g, "ا").replace(/ى/g, "ي").replace(/ة/g, "ه").replace(/\s+/g, ""); }}
  var map = L.map("map").setView([{city["coordinates"]["lat"]}, {city["coordinates"]["lon"]}], 11);
  L.tileLayer("https://tile.openstreetmap.org/{{z}}/{{x}}/{{y}}.png", {{attribution: "&copy; OpenStreetMap contributors", maxZoom: 18}}).addTo(map);
  var layer = L.layerGroup().addTo(map);
  function draw() {{
    var fu = document.getElementById("f-unit").value;
    var nq = norm(document.getElementById("f-q").value), n = 0;
    layer.clearLayers();
    data.forEach(function (m) {{
      if (fu && m.unit !== fu) return;
      if (nq && norm(m.name).indexOf(nq) === -1) return;
      n++;
      L.circleMarker([m.lat, m.lon], {{radius: 8, color: "#16745c", fillOpacity: 0.7}})
        .addTo(layer)
        .bindPopup("<b>" + m.name + "</b><br>" + (m.unit || "") + "<br><a href='../village/" + m.id + "/'>صفحة القرية</a>");
    }});
    document.getElementById("f-count").textContent = n + " قرية على الخريطة";
  }}
  ["f-unit"].forEach(function (i) {{ document.getElementById(i).addEventListener("change", draw); }});
  document.getElementById("f-q").addEventListener("input", draw);
  document.getElementById("f-reset").addEventListener("click", function () {{
    document.getElementById("f-q").value = "";
    ["f-unit"].forEach(function (i) {{ var e = document.getElementById(i); e.value = ""; e.dispatchEvent(new Event("change")); }});
    draw();
  }});
  draw();
}});
</script>
<script src="../assets/js/combobox.js" defer></script>'''
map_page += foot(1)
write("map/index.html", map_page)

write_sitemap()
print("map page added")

# ---------- /browse/ advanced filters (Phase 11) ----------
def norm_ar(s):
    import unicodedata as uc
    s = uc.normalize("NFKD", s or "")
    s = "".join(c for c in s if not uc.combining(c))
    for a, b in [("أ","ا"),("إ","ا"),("آ","ا"),("ى","ي"),("ة","ه")]:
        s = s.replace(a,b)
    return s.replace(" ","")

browse = []
for u in units:
    browse.append({"id": u["id"], "kind": "unit", "type": "unit", "name": u["name_ar"],
                   "unit": u["name_ar"], "_status": u["verification_status"], "coords": bool(u.get("coordinates")),
                   "href": "../local-unit/" + u["id"] + "/", "parent_id": None})
VID2 = {v["id"]: v for v in villages}
for v in villages:
    browse.append({"id": v["id"], "kind": "village", "type": v["type"], "name": v["name_ar"],
                   "unit": v.get("local_unit"), "_status": v["verification_status"], "coords": bool(v.get("coordinates")),
                   "href": "../village/" + v["id"] + "/", "parent_id": None})
for h in hamlets:
    pv = next((x for x in villages if norm_ar(x["name_ar"]) == norm_ar(h.get("parent_village"))), None)
    browse.append({"id": h["id"], "kind": "hamlet", "type": "hamlet_izba", "name": h["name_ar"],
                   "unit": h.get("local_unit"), "_status": h["verification_status"], "coords": False,
                   "href": ("../village/" + pv["id"] + "/") if pv else "../hamlets/", "parent_id": pv["id"] if pv else None})
# business records join browse data
biz = []
CATSLUGS = {}
biz_path = os.path.join(ROOT, "data/businesses/records.json")
if os.path.exists(biz_path):
    for sec in json.load(open(os.path.join(ROOT,"data/categories/categories.json"),encoding="utf-8"))["records"]:
        CATSLUGS[sec["slug"]] = sec["name_ar"]
    for r in json.load(open(biz_path,encoding="utf-8"))["records"]:
        v = V.get(r["location"].get("village_id") or "")
        unit_name = v["local_unit"] if v else None
        # Phone/WhatsApp are booleans for the filter only, and only for a
        # number that is actually displayed: present and not vetoed by
        # phone_consent False (admin toggle / submitter refusal). Legacy
        # records with no consent field keep their already-public number,
        # matching publish_bridge. No phone number enters the index.
        _shown = r.get("phone_consent") is not False
        browse.append({"id": r["id"], "kind": "business", "type": "business", "name": r["name_ar"],
                       "unit": unit_name or ("مدينة المحلة الكبرى" if (r["location"].get("area_type")=="city" and not r["location"].get("village_id")) else ""),
                       "_status": r["verification_status"], "coords": bool(r["location"].get("coordinates")),
                       "phone": bool(r["contact"].get("phone")) and _shown,
                       "whatsapp": bool(r["contact"].get("whatsapp")) and _shown,
                       "sector": r["category_slug"],
                       "href": "../business/" + r["id"] + "/", "parent_id": r["location"].get("village_id")})
    biz = [1]
# Sort once at build time (same rank-then-name order browse.js used before),
# then drop the internal status: data/browse-index.json carries display and
# filter fields only — no source fields, no status, no phone numbers.
_RANK = {"verified_official": 0, "VERIFIED": 0, "PUBLISHED": 1, "reported_secondary": 2, "UNVERIFIED": 3}
browse.sort(key=lambda r: (_RANK.get(r.pop("_status", None), 4), r["name"]))
os.makedirs(os.path.join(ROOT, "data"), exist_ok=True)
with open(os.path.join(ROOT, "data", "browse-index.json"), "w", encoding="utf-8") as _bf:
    json.dump({"records": browse}, _bf, ensure_ascii=False, separators=(",", ":"))
print("browse-index.json written:", len(browse), "records")
unit_opts2 = '<option value="مدينة المحلة الكبرى">مدينة المحلة الكبرى</option>' + "".join(f'<option value="{e(u["name_ar"])}">{e(u["name_ar"])}</option>' for u in sorted(units, key=lambda x: x["id"]))
sector_opts = "".join(f'<option value="{k}">{e(v)}</option>' for k,v in CATSLUGS.items()) if biz else ""
bpage = head("تصفح وفلترة | دليل المحلة الكبرى", "بحث وفلاتر متقدمة على المناطق الموثقة: الوحدة، القرية، توفر الإحداثيات.", 1, "browse/", noindex=True)
bpage += '<section class="ph"><div class="wrap">' + crumbs([("تصفح وفلترة", "browse/"), ("البحث المتقدم", "")], 1)
bpage += f'<h1>تصفح وفلترة</h1><p>{len(browse)} سجلاً في الدليل. فلاتر الأنشطة (التصنيف، الهاتف، واتساب) تعمل على سجلات الأنشطة المنشورة في الدليل.</p></div></section>'
biz_filters = ('''
<div><label for="b-sector">التصنيف</label><select id="b-sector"><option value="">كل القطاعات</option>''' + sector_opts + '''</select></div>
<div><label for="b-phone">توفر هاتف</label><select id="b-phone"><option value="">الكل</option><option value="yes">متوفر</option><option value="no">غير متوفر</option></select></div>
<div><label for="b-whatsapp">توفر واتساب</label><select id="b-whatsapp"><option value="">الكل</option><option value="yes">متوفر</option><option value="no">غير متوفر</option></select></div>''' if biz else "")
bpage += '<style>.cb-input{padding-inline-start:70px}</style>'
bpage += f'''<div class="wrap body">
<div class="filters">
<div><label for="b-q">بحث بالاسم</label><input id="b-q" type="search" placeholder="اسم قرية أو وحدة أو عزبة أو نشاط…"></div>
<div><label for="b-kind">نوع السجل</label><select id="b-kind"><option value="">الكل</option><option value="unit">وحدات محلية</option><option value="village">قرى</option><option value="hamlet">عزب</option><option value="business">أنشطة</option></select></div>
<div><label for="b-unit">الوحدة المحلية</label><select id="b-unit" data-combobox><option value="">كل الوحدات</option>{unit_opts2}</select></div>
<div><label for="b-village">القرية</label><select id="b-village" data-combobox><option value="">كل القرى</option></select></div>
<div><label for="b-coords">الإحداثيات</label><select id="b-coords"><option value="">الكل</option><option value="yes">متوفرة</option><option value="no">غير متوفرة</option></select></div>
{biz_filters}
</div>
<div class="filter-bar"><p id="b-count" class="sub" role="status" aria-live="polite">جارٍ تحميل البيانات…</p><button type="button" class="btn ghost" id="b-reset">إعادة ضبط الفلاتر</button></div>
<div class="tblwrap"><table class="dt"><tr><td><b>الاسم</b></td><td><b>النوع</b></td><td><b>الوحدة</b></td><td><b>التصنيف</b></td><td><b>إحداثيات</b></td></tr><tbody id="b-results"></tbody></table></div>
<nav id="b-pager" class="filter-bar" aria-label="ترقيم النتائج"></nav>
<noscript><p>البحث والفلترة يحتاجان تفعيل JavaScript. يمكنك تصفح <a href="../categories/">الأنشطة</a> و<a href="../villages/">القرى</a> مباشرة.</p></noscript>
</div>
<script src="../assets/js/combobox.js" defer></script>
<script src="../assets/js/browse.js" defer></script>'''
bpage += foot(1)
write("browse/index.html", bpage)
write_sitemap()
print("browse added (noindex, excluded from sitemap)")

# ---------- /contact/ ----------
contact = head("تواصل معنا | دليل المحلة الكبرى",
    "تواصل مع دليل المحلة الكبرى بالبريد الإلكتروني لتصحيح بيانات نشاط أو طلب حذفها أو الاستفسار عن الدليل.", 1, "contact/")
contact += '''<section class="ph"><div class="wrap"><ol class="crumbs"><li><a href="../">الرئيسية</a></li><li>تواصل معنا</li></ol>
<h1>تواصل معنا</h1><p>يسعدنا سماعك بخصوص دليل المحلة الكبرى.</p></div></section>
<div class="wrap body prose">
<div id="activity-complete" hidden></div>
<h2>البريد الإلكتروني</h2>
<p><a class="btn pri" href="mailto:info@daleelelmahalla.com"><span dir="ltr">info@daleelelmahalla.com</span></a></p>
<h2>إضافة نشاط جديد</h2>
<p>لإضافة نشاطك إلى الدليل استخدم <a href="../add/">صفحة أضف نشاطك</a>؛ يصل الطلب للمراجعة ولا يُنشر قبل اعتماده.</p>
<h2>تصحيح بيانات أو طلب حذف</h2>
<p>إذا وجدت بيانات غير صحيحة عن نشاطك، أو أردت تعديلها أو حذفها من الدليل، راسلنا بالبريد واذكر اسم النشاط ورابط صفحته في الدليل والتصحيح المطلوب، وما يثبت صلتك بالنشاط إن أمكن. تُراجع الطلبات قبل تنفيذ أي تغيير.</p>
<h2>متى يصلك الرد؟</h2>
<p>نراجع الرسائل والطلبات تباعاً، وقد يستغرق الرد بعض الوقت بحسب حجم الطلبات. إذا كان طلبك تصحيحاً عاجلاً لبيانات خاطئة، اذكر ذلك في عنوان الرسالة.</p>
</div>
<script>
(function(){var q=new URLSearchParams(location.search);var code=(q.get('activity')||'').trim();var name=(q.get('name')||'').trim();
if(!/^b[0-9]{5}$/.test(code))return;var box=document.getElementById('activity-complete');if(!box)return;
function el(t,a,txt){var e=document.createElement(t);if(a)for(var k in a)e.setAttribute(k,a[k]);if(txt)e.textContent=txt;return e}
box.appendChild(el('h2',null,'تكملة بيانات نشاطك'));
box.appendChild(el('p',null,'أنت بتكمل بيانات نشاط موجود أصلاً في الدليل، فمش هيتعمل نشاط جديد ولا تكرار. الطلب يوصل لإدارة الدليل مرتبطاً بالنشاط، ويتراجع قبل أي نشر.'));
var form=el('form',{novalidate:''});
var honey=el('input',{type:'text',tabindex:'-1',autocomplete:'off','aria-hidden':'true',style:'position:absolute;inset-inline-start:-9999px;width:1px;height:1px;opacity:0'});form.appendChild(honey);
function field(label,input,help){var w=el('div',{style:'margin-bottom:16px'});var id='upd-'+Math.random().toString(36).slice(2,8);input.id=id;
w.appendChild(el('label',{'for':id,style:'display:block;font-size:14px;margin-bottom:2px'},label));w.appendChild(input);
if(help)w.appendChild(el('div',{style:'font-size:12px;color:var(--mute)'},help));
var err=el('div',{role:'alert',style:'color:var(--bad);font-size:13px'});w.appendChild(err);form.appendChild(w);return{input:input,err:err}}
var inpStyle='width:100%;font:inherit;border:1px solid var(--line);border-radius:4px;padding:9px 10px;background:var(--bg);color:var(--ink)';
var fName=field('اسم النشاط',el('input',{type:'text',readonly:'',value:name||code,style:inpStyle}));
var fCode=field('كود النشاط',el('input',{type:'text',readonly:'',value:code,dir:'ltr',style:inpStyle}));
var fSender=field('اسمك *',el('input',{type:'text',style:inpStyle,maxlength:'80'}));
var fContact=field('وسيلة تواصل معك (هاتف أو بريد) *',el('input',{type:'text',style:inpStyle,maxlength:'80'}),'للمراجعة فقط، ولا تُعرض للزوار.');
var fHours=field('مواعيد العمل',el('input',{type:'text',style:inpStyle,maxlength:'300',placeholder:'مثال: يومياً من 9 صباحاً إلى 11 مساءً'}));
var fDesc=field('وصف أو تصحيحات',el('textarea',{rows:'4',style:inpStyle,maxlength:'3000'}));
var fImg=field('رابط صورة أو منيو (اختياري)',el('input',{type:'url',dir:'ltr',style:inpStyle,maxlength:'500',placeholder:'https://'}),'رابط صورة أو منيو منشور، وهنراجعه قبل النشر.');
var chkWrap=el('div',{style:'margin-bottom:16px'});var chk=el('input',{type:'checkbox',style:'width:auto;min-height:0;margin-inline-end:8px'});
var chkLbl=el('label',{style:'display:flex;align-items:flex-start'});chkLbl.appendChild(chk);
chkLbl.appendChild(el('span',null,'أقر بأن لي صلة بهذا النشاط وأن البيانات صحيحة، وأعلم أنها لا تُنشر قبل مراجعتها *'));
chkWrap.appendChild(chkLbl);var chkErr=el('div',{role:'alert',style:'color:var(--bad);font-size:13px'});chkWrap.appendChild(chkErr);form.appendChild(chkWrap);
var btn=el('button',{type:'submit','class':'btn pri'},'إرسال طلب التكملة');form.appendChild(btn);
var st=el('p',{'aria-live':'polite',style:'margin-top:12px'});form.appendChild(st);box.appendChild(form);box.hidden=false;
var pendingRef=null;
form.addEventListener('submit',function(ev){ev.preventDefault();st.textContent='';st.className='';
function bad(f,m){f.err.textContent=m;return m?1:0}
var n=0;n+=bad(fSender,fSender.input.value.trim().length<2?'هذا الحقل مطلوب':'');
var cv=fContact.input.value.trim();n+=bad(fContact,/^[^@\s]+@[^@\s]+\.[^@\s]{2,}$/.test(cv)||/^\+?[\d\s\-()]{7,20}$/.test(cv)?'':'أدخل هاتفاً أو بريداً صحيحاً');
var hv=fHours.input.value.trim(),dv=fDesc.input.value.trim(),iv=fImg.input.value.trim();
n+=bad(fDesc,hv||dv||iv?'':'اكتب مواعيد العمل أو وصفاً/تصحيحاً أو رابط صورة/منيو');
n+=bad(fImg,!iv||/^https?:\/\/[^\s.]+\.[^\s]{2,}$/i.test(iv)?'':'أدخل رابطاً صحيحاً يبدأ بـ http');
chkErr.textContent=chk.checked?'':'الإقرار مطلوب';if(!chk.checked)n++;
if(n){st.className='notice';st.textContent='صحّح الحقول المحددة ثم أعد المحاولة.';return}
if(honey.value){st.textContent='تم استلام طلبك.';return}
var last=0;try{last=+(localStorage.getItem('mg-last-update')||0)}catch(e){}
if(Date.now()-last<30000){st.className='notice';st.textContent='انتظر قليلاً قبل إرسال طلب آخر.';return}
if(!pendingRef)pendingRef='MG-'+new Date().toISOString().slice(0,10).replace(/-/g,'')+'-'+Math.random().toString(36).slice(2,7).toUpperCase();
var body={'رقم الطلب':pendingRef,'نوع الطلب':'تكملة بيانات نشاط','كود النشاط':code,'اسم النشاط':name||code,
'رابط صفحة النشاط':'https://www.daleelelmahalla.com/business/'+code+'/',
'اسمك':fSender.input.value.trim(),'وسيلة تواصل معك (هاتف أو بريد)':cv,
'أقر بأن لي صلة بهذا النشاط وأن البيانات صحيحة، وأعلم أنها لا تُنشر قبل مراجعتها':'نعم',
'وقت الإرسال':new Date().toISOString(),'الصفحة':location.href.split('?')[0]};
if(hv)body['مواعيد العمل']=hv;if(dv)body['وصف أو تصحيحات']=dv;if(iv)body['رابط صورة أو منيو']=iv;
btn.disabled=true;btn.textContent='جارٍ الإرسال…';
fetch('../data/settings.json').then(function(r){return r.json()}).then(function(cfg){var c=cfg.intake||{};
if(c.provider!=='supabase'||!c.supabase_url||!c.supabase_anon_key)throw new Error('off');
return fetch(c.supabase_url.replace(/\/$/,'')+'/rest/v1/rpc/submit_activity_update',{method:'POST',
headers:{'Content-Type':'application/json','Accept':'application/json',apikey:c.supabase_anon_key,Authorization:'Bearer '+c.supabase_anon_key},
body:JSON.stringify({p_payload:body})})}).then(function(r){return r.json().catch(function(){return{}}).then(function(j){
if(!r.ok||j.ok!==true||!j.request_no)throw new Error(r.status);return j})}).then(function(j){
try{localStorage.setItem('mg-last-update',String(Date.now()))}catch(e){}
form.hidden=true;var done=el('div',{role:'status'});
done.appendChild(el('h3',null,j.duplicate?'طلبك ده وصل قبل كده':'تم استلام طلبك'));
done.appendChild(el('p',null,'رقم الطلب: '+j.request_no+' — مرتبط بنشاط '+(name||code)+' ('+code+') وقيد المراجعة. مش هيتنشر أي تعديل قبل مراجعة إدارة الدليل.'));
box.appendChild(done);done.scrollIntoView({behavior:'smooth',block:'start'});
}).catch(function(){btn.disabled=false;btn.textContent='إرسال طلب التكملة';st.className='notice';st.setAttribute('role','alert');
st.textContent='نعتذر، خدمة استقبال الطلبات غير متاحة مؤقتاً. يرجى المحاولة مرة أخرى لاحقاً.'})});})();
</script>'''
contact += foot(1)
write("contact/index.html", contact)
write_sitemap()
print("contact page built")


# ---------- /about/ (SEO item 5: standalone entity page) ----------
# Counts and the update date are computed at build time (Africa/Cairo),
# never hardcoded; the publish bridge rebuilds every few minutes, so both
# stay current. No source/methodology talk on public pages (Yusuf rule).
from datetime import datetime as _dt
try:
    from zoneinfo import ZoneInfo as _ZI
    _about_today = _dt.now(_ZI("Africa/Cairo")).date().isoformat()
except Exception:
    _about_today = _dt.now().date().isoformat()
_about_biz = len(load("data/businesses/records.json")) if os.path.exists(biz_path) else 0
_org_ld = {"@context": "https://schema.org", "@graph": [
    {"@type": "Organization", "@id": BASE_URL + "/#organization",
     "name": "دليل المحلة الكبرى",
     "alternateName": ["دليل المحلة", "Mahalla El-Kubra Guide"],
     "url": BASE_URL + "/", "email": "info@daleelelmahalla.com",
     "logo": BASE_URL + "/assets/images/logo-icon.png",
     "areaServed": [{"@type": "City", "name": "المحلة الكبرى"},
                    {"@type": "AdministrativeArea", "name": "مركز المحلة الكبرى، محافظة الغربية، مصر"}],
     "sameAs": ["https://www.facebook.com/daleelelmahalla"]},
    {"@type": "WebSite", "@id": BASE_URL + "/#website", "url": BASE_URL + "/",
     "name": "دليل المحلة الكبرى",
     "alternateName": ["دليل المحلة", "Mahalla El-Kubra Guide"],
     "inLanguage": "ar-EG",
     "publisher": {"@id": BASE_URL + "/#organization"}}]}
about = head("عن الدليل | دليل المحلة الكبرى",
    "عن دليل المحلة الكبرى: إدارة الدليل ونطاق تغطيته لمدينة المحلة الكبرى ومركزها وقراها، وسياسة النشر والمراجعة والاعتماد، ووسيلة التواصل مع الإدارة.",
    1, "about/")
about += ('<section class="ph"><div class="wrap">' + crumbs([("عن الدليل", "")], 1) +
    '<h1>عن الدليل</h1><p>دليل المحلة الكبرى مرجع محلي عربي يجمع مدينة المحلة الكبرى ومركزها وقراها وعزبها وخدماتها وأنشطتها في مكان واحد يسهل البحث فيه.</p></div></section>')
about += ('<div class="wrap body prose">'
    '<h2>من يدير الدليل؟</h2>'
    '<p>يدير الدليل فريق إدارة دليل المحلة الكبرى، وهو المسؤول عن مراجعة ما يُنشر فيه واعتماده وتحديثه والرد على طلبات التصحيح والحذف. بيانات موثقة ومراجعة من إدارة الدليل، ويظهر للزائر ما تم اعتماده فقط.</p>'
    '<h2>نطاق التغطية</h2>'
    '<p>يغطي الدليل مدينة المحلة الكبرى بحييها، ومركز المحلة الكبرى بوحداته المحلية الـ' + str(len(units)) + ' وقراه الـ' + str(len(villages)) + ' وعزبها التابعة، بمحافظة الغربية. ويضم الدليل حالياً ' + str(_about_biz) + ' سجل نشاط منشوراً، والعدد يتحدث مع كل نشر جديد.</p>'
    '<h2>سياسة النشر والمراجعة والاعتماد</h2>'
    '<ul>'
    '<li>مساهمات السكان وأصحاب الأنشطة والمقالات المقترحة تمر بمراجعة إدارة الدليل قبل النشر، ولا تظهر للزائر قبل اعتمادها.</li>'
    '<li>رقم هاتف صاحب النشاط لا يُنشر إلا بموافقته الصريحة، وبيانات التواصل المرسلة للمراجعة لا تُعرض للزوار.</li>'
    '<li>الحقول غير المتوفرة تُخفى ولا تُملأ بقيم افتراضية، ولا نعرض تقييمات أو مراجعات.</li>'
    '<li>طلبات تصحيح البيانات أو حذفها تُراجع قبل تنفيذ أي تغيير، ويمكن لصاحب النشاط طلب تعديل بياناته أو إخفائها بالتواصل مع الإدارة.</li>'
    '</ul>'
    '<h2>آخر تحديث</h2>'
    '<p>آخر تحديث لبيانات الدليل: <time datetime="' + _about_today + '">' + _about_today + '</time> (بتوقيت القاهرة)، ويُحدَّث هذا التاريخ تلقائياً مع كل إعادة بناء للموقع.</p>'
    '<h2>تواصل مع إدارة الدليل</h2>'
    '<p>للاستفسار أو تصحيح بيانات نشاط أو طلب حذفها: <a href="mailto:info@daleelelmahalla.com"><span dir="ltr">info@daleelelmahalla.com</span></a>، أو من <a href="../contact/">صفحة تواصل معنا</a>. ولإضافة نشاطك استخدم <a href="../add/">صفحة أضف نشاطك</a>.</p>'
    '<h2>بحث شائع في المحلة الكبرى</h2><ul>'
    '<li><a href="../category/food-restaurants/">مطاعم المحلة الكبرى</a></li>'
    '<li><a href="../category/health-medical/">عيادات وصيدليات المحلة الكبرى</a></li>'
    '<li><a href="../category/trade-shopping/">محلات وأرقام المحلة الكبرى</a></li>'
    '<li><a href="../categories/">كل أنشطة وخدمات المحلة الكبرى وقراها</a></li></ul>'
    '</div>')
about += '<script type="application/ld+json">' + json.dumps(_org_ld, ensure_ascii=False) + '</script>'
about += foot(1)
write("about/index.html", about)
write_sitemap()
print("about page built")

# ---------- /favorites/ (user favorites, localStorage; noindex, not in sitemap) ----------
fav = head("مفضلتي | دليل المحلة الكبرى",
    "أنشطتك ومقالاتك المفضلة في دليل المحلة الكبرى، محفوظة على جهازك.", 1, "favorites/", noindex=True)
fav += '''<section class="ph"><div class="wrap"><ol class="crumbs"><li><a href="../">الرئيسية</a></li><li>مفضلتي</li></ol>
<h1>★ مفضلتي</h1><p>الأنشطة والمقالات التي حفظتها على هذا الجهاز، للوصول إليها بسرعة.</p></div></section>
<div class="wrap body" data-fav-list><p>جارٍ تحميل مفضلتك…</p></div>'''
fav += foot(1)
write("favorites/index.html", fav)
print("favorites page built")

build_blog.build()
write_sitemap()
print("blog built + sitemap")
