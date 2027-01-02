# -*- coding: utf-8 -*-
"""Build /add/index.html (submission page). Run after build_pages. Form fields live in data/forms.json,
intake config in data/settings.json. Nothing is published from here: submissions only reach a reviewer."""
import os, datetime
from brand_identity import brand_html

ROOT = os.environ.get("SITE_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BASE_URL = "https://www.daleelelmahalla.com"
T = "أضف نشاطك إلى دليل المحلة الكبرى"
D = "قدّم بيانات نشاطك ليراجعها الدليل. الحقول المعلّمة بـ * إلزامية حتى لا يتوقف نشر نشاطك بعد اعتماده. لا يُنشر أي نشاط قبل مراجعته واعتماده."
page = f"""<!DOCTYPE html>
<html lang="ar-EG" dir="rtl"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{T} | دليل المحلة الكبرى</title>
<meta name="description" content="{D}">
<link rel="canonical" href="{BASE_URL}/add/"><meta property="og:url" content="{BASE_URL}/add/">
<meta property="og:type" content="website"><meta property="og:title" content="{T}"><meta property="og:description" content="{D}"><meta property="og:locale" content="ar_EG"><meta property="og:site_name" content="دليل المحلة الكبرى"><meta name="twitter:card" content="summary_large_image">
<meta property="og:image" content="{BASE_URL}/assets/images/og-ar.png">
<link rel="stylesheet" href="../assets/css/style.css">
</head><body>
<a class="skip" href="#main">تخطَّ إلى المحتوى</a>
<header class="hdr"><div class="wrap">
<a class="logo" href="../">دليل المحلة الكبرى</a>
<nav class="nav" aria-label="القائمة الرئيسية">
<a href="../">الرئيسية</a><a href="../categories/">الأنشطة</a><a href="../villages/">القرى</a><a href="../add/" aria-current="page">أضف نشاطك</a><details class="nav-more"><summary>المزيد</summary><div class="nav-more-menu"><a href="../local-units/">الوحدات</a><a href="../map/">الخريطة</a><a href="../browse/">تصفح وفلترة</a><a href="../blog/">المقالات</a><a href="../contact/">تواصل معنا</a></div></details>
</nav>
<div class="tools"><button class="btn" data-theme-toggle aria-pressed="false">الوضع الليلي</button></div>
</div></header>
<main id="main">
<div class="wrap prose" style="padding-block:32px">
<ol class="crumbs"><li><a href="../">الرئيسية</a></li><li>أضف نشاطك</li></ol>
<h1>{T}</h1>
<p>{D}</p>
<div class="addgrid">
<div><div id="intake"></div><noscript><p class="notice">يتطلب النموذج تفعيل JavaScript.</p></noscript></div>
<aside class="addside"><h2>ما يحدث بعد الإرسال</h2><ul>
<li>يراجع القائم على الدليل البيانات يدوياً قبل أي إدراج.</li>
<li>لا يُنشر أي نشاط تلقائياً، وقد يُرفض الطلب أو يُطلب استكماله.</li>
<li>يظهر للزائر ما تم اعتماده فقط بعد مراجعة إدارة الدليل.</li>
<li>اختر المنطقة مدينةً أو قرية محددة، والتخصص من قائمة القطاع، حتى لا يتوقف النشر بعد الاعتماد.</li>
<li>رقم الهاتف إلزامي للمراجعة، ولا يُنشر إلا إذا اخترت «نعم» صراحة في موافقة النشر.</li>
<li>بيانات التواصل معك تبقى عند المراجع ولا تُعرض.</li></ul></aside>
</div></div>
</main>
<footer class="ftr"><div class="wrap"><p><a href="../about/">عن الدليل</a> · <a href="../contact/">تواصل معنا</a> · <a href="mailto:info@daleelelmahalla.com"><span dir="ltr">info@daleelelmahalla.com</span></a></p><div class="base"><span>© {datetime.datetime.now().year} دليل المحلة الكبرى</span></div></div></footer>
<script src="../assets/js/main.js" defer></script><script src="../assets/js/form.js" defer></script>
</body></html>
"""
os.makedirs(os.path.join(ROOT, "add"), exist_ok=True)
open(os.path.join(ROOT, "add", "index.html"), "w", encoding="utf-8").write(brand_html(page, "add/index.html"))
# sitemap entry
sp = os.path.join(ROOT, "sitemap.xml"); s = open(sp, encoding="utf-8").read()
u = f"{BASE_URL}/add/"
if u not in s:
    s = s.replace("</urlset>", f"<url><loc>{u}</loc></url>\n</urlset>"); open(sp, "w", encoding="utf-8").write(s)
print("add page built")
