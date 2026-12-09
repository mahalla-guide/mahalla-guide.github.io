# دليل الصيانة والتشغيل — دليل المحلة الكبرى (النسخة الثابتة)

## إعادة البناء الكامل (بعد أي تعديل بيانات)
```bash
python3 scripts/build_geography.py       # الجغرافيا من السجلات + القرارات
python3 scripts/merge_wikidata_coords.py # إحداثيات Wikidata المطابقة فقط
python3 scripts/build_businesses.py      # سجلات الأنشطة من مستخرج OSM المحفوظ
python3 scripts/build_overture.py        # دمج Overture (يتطلب /tmp/overture-mahalla.geojson)
python3 scripts/dedupe_businesses.py     # دمج المكررات (اسم + قرب/هاتف)
python3 scripts/build_directory.py       # صفحات /categories /category /business (يحذف ويعيد بناءها)
python3 scripts/build_site.py            # الرئيسية + فهرس البحث + sitemap الجذر
python3 scripts/build_pages.py           # صفحات الجغرافيا + الخريطة + التصفح + sitemap النهائي
python3 tests/validate.py                # يجب أن ينتهي exit=0
```
الترتيب مهم: بيانات أولاً، ثم صفحات، ثم فحص. build_directory.py يحذف مجلدات business/category/categories قبل بنائها (لا تضع ملفات يدوية فيها).

## تحديث بيانات OSM/Overture (كل بضعة أشهر)
1. حمّل مستخرج Geofabrik الجديد: https://download.geofabrik.de/africa/egypt-latest.osm.pbf إلى /tmp/egypt.osm.pbf
2. أعد تشغيل استخراج POI (انظر سكربتات extract_pois.py/extract_ways.py في سجل العمل) وانسخ الناتج إلى data/businesses/osm-extract-*.json مع تحديث التاريخ داخل build_businesses.py.
3. حمّل Overture: `overturemaps download --bbox=31.00,30.85,31.30,31.10 -f geojson -t place -o /tmp/overture-mahalla.geojson`
4. أعد البناء الكامل أعلاه، وراجع metadata.dedupe_pass وoverture_merge في data/businesses/records.json.

## إضافة/تصحيح سجل يدوياً
عدّل السجل في data/businesses/records.json مباشرة (أو أضف سكربت تصحيح)، مع: تحديث last_reviewed، إضافة مصدر التصحيح في sources، ثم إعادة البناء من build_directory.py فصاعداً. لا تعدّل صفحات HTML يدوياً أبداً — كلها مولّدة.

## الحالات المسموحة
الجغرافيا: verified_official / reported_secondary. الأنشطة: VERIFIED / PUBLISHED / PENDING / INCOMPLETE / UNVERIFIED / REJECTED. المعنى موثق في docs/PHASE5_DATA_MODEL.md.

## الفحص الآلي (tests/validate.py)
يغطي: الحقول الإلزامية والأنماط والحالات والتكامل المرجعي ونطاقات الإحداثيات وعدم التكرار (بيانات) + زحف روابط داخلي كامل + قائمة بيضاء للروابط الخارجية + فحص placeholders. أي مصدر خارجي جديد يُضاف نطاقه لـ ALLOWED_EXT.
