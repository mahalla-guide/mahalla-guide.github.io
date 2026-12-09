# دليل المحلة الكبرى — النسخة الثابتة

دليل عربي ثابت (static) لمركز ومدينة المحلة الكبرى، الغربية: جغرافيا موثقة + دليل أنشطة بمصادر معلنة وحالات تحقق على كل سجل. مبني للنشر على GitHub Pages على https://www.daleelelmahalla.com/ (لم يُنشر بعد — يتطلب موافقة المستخدم الصريحة).

مشروع مستقل تماماً عن مشروع mahalla-guide القديم (Render) — لا يمسه ولا يخلط بياناته.

## الأرقام (2026-12-09، محسوبة من البيانات)
- 2627 صفحة حقيقية: رئيسية، 58 قرية، 16 وحدة محلية، فهارس، خريطة، تصفح، 12 قطاعاً، 2534 صفحة نشاط.
- 93 سجل مناطق موثق (16 وحدة + 58 قرية مسماة + 19 عزبة مؤكدة بالقرارات).
- 2534 سجل أنشطة من مصدرين مفتوحين معلنين (OSM + Overture)، 3 منها بمصدرين.
- sitemap.xml بكل الصفحات، robots.txt، manifest، OG عربي، Schema.org.

## البنية
```
index.html  browse/  map/  villages/  village/  local-units/  local-unit/
hamlets/  categories/  category/  business/
assets/ (css/js/fonts/images)  data/ (geography/categories/businesses/schema)
scripts/ (البناء)  tests/validate.py  docs/
```

## البناء والفحص
انظر docs/MAINTENANCE.md — الترتيب: بيانات ثم صفحات ثم `python3 tests/validate.py` (يجب exit=0).

## التوثيق
- docs/MAHALLA_PROJECT_DISCOVERY_REPORT.md — الاكتشاف والنطاق
- docs/MAHALLA_GEOGRAPHICAL_COMPLETENESS_REPORT.md — الاكتمال الجغرافي والفجوات
- docs/PHASE4_INFORMATION_ARCHITECTURE.md — البنية وعناوين URL
- docs/PHASE5_DATA_MODEL.md — نموذج البيانات والحالات
- docs/PHASE12_13_MAP_SEO.md — الخريطة وSEO
- docs/DATA_SOURCES.md — كل المصادر وتراخيصها وتواريخها
- docs/MAINTENANCE.md — الصيانة والتحديث
- docs/TEST_REPORT.md — ما اختُبر وما لم يُختبر بصراحة

## النشر على GitHub Pages (عند الموافقة)
1. إنشاء مستودع عام باسم mahalla-guide.github.io على حساب YusufMawj (أو حساب المستخدم).
2. رفع هذه الشجرة كما هي (تشمل .nojekyll و404.html وCNAME = www.daleelelmahalla.com).
3. Settings → Pages → Deploy from branch → main / root.
كل الروابط المطلقة مبنية على BASE_URL=https://www.daleelelmahalla.com (متغير في scripts/).

## القواعد الحاكمة (لا تُكسر)
- لا بيانات مختلقة؛ كل سجل بمصدر معلن وحالة تحقق وتاريخ مراجعة.
- الحقول الغائبة تُخفى ولا تُملأ بقيم افتراضية. لا تقييمات ولا مراجعات وهمية.
- لا نسب لقرية/وحدة بلا دليل؛ الإسناد التلقائي بالمسافة موسوم صراحة.
- تراخيص البيانات في LICENSE-DATA.md.
