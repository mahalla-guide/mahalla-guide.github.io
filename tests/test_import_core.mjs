// Offline tests for admin/import-core.mjs — run: node tests/test_import_core.mjs
import { readFileSync } from 'node:fs';
import assert from 'node:assert';
import { parseCSV, parseXLSX, validateImport, phoneKey, normName, buildTemplateXLSX }
  from '../admin/import-core.mjs';

const cats = JSON.parse(readFileSync('data/categories/categories.json')).records;
const villages = JSON.parse(readFileSync('data/geography/villages.json')).records;
const directory = [
  { id: 'b00002', name_ar: 'صيدلية د/أسماء عبيد', contact: { phone: '01012345678' }, location: { village_id: null } },
];
const requests = [
  { request_no: 'MG-1', business_name: 'محل قائم', status: 'مرفوض',
    payload: { 'اسم النشاط': 'محل قائم', 'رقم هاتف النشاط': '+201098765432' } },
];
const ctx = { cats, villages, directory, requests };
const H = ['اسم النشاط*', 'القطاع*', 'التخصص*', 'المنطقة*', 'العنوان بالتفصيل*',
  'وصف مختصر*', 'رقم هاتف النشاط*', 'موافقة نشر الهاتف*', 'الموقع أو فيسبوك',
  'مواعيد العمل', 'مصدر البيانات*', 'ملاحظات'];
const good = ['مخبز الشروق', 'المطاعم والأغذية', 'المخابز', 'بلقينا',
  'شارع الجمهورية بجوار المدرسة', 'مخبز ينتج الخبز البلدي والحلويات الشرقية يومياً لأهالي القرية',
  '01055554444', 'نعم', '', 'يومياً 6 صباحاً – 10 مساءً', 'زيارة ميدانية', ''];

// phone normalization: +20 / 0020 / 0 are the same number
assert.equal(phoneKey('+20 101 234 5678'), phoneKey('01012345678'));
assert.equal(phoneKey('00201012345678'), phoneKey('01012345678'));
assert.equal(normName('صيدلية النُّور'), normName('صيدليه النور'));

// valid row maps sector/area names to slugs/ids
let r = validateImport([H, good], ctx);
assert.equal(r.fatal, null); assert.equal(r.valid, 1);
assert.equal(r.rows[0].payload['القطاع'], 'food-restaurants');
assert.equal(r.rows[0].payload['المنطقة'], 'v016'); // بلقينا
assert.equal(r.rows[0].payload['مواعيد العمل'], 'يومياً 6 صباحاً – 10 مساءً');
// dual-key payload: English aliases mirror the Arabic canonical keys so a
// drifted live import_requests RPC rebuilding from English keys cannot drop
// address/description or store the slug as category_label
const pl = r.rows[0].payload;
assert.equal(pl['العنوان بالتفصيل'], good[4]);
assert.equal(pl.address, good[4]);
assert.equal(pl['وصف مختصر للنشاط'], good[5] + ' [phone-consent:yes]');
assert.equal(pl['وصف مختصر'], good[5] + ' [phone-consent:yes]');
assert.equal(pl.description, good[5] + ' [phone-consent:yes]');
assert.equal(pl.category_slug, 'food-restaurants');
assert.equal(pl.category_label, 'المطاعم والأغذية');
assert.equal(pl.name, good[0]);
assert.equal(pl.area, 'v016');
assert.equal(pl.phone, good[6]);
assert.equal(pl.consent_publish_phone, 'نعم');
assert.equal(pl.telephone, good[6]); assert.equal(pl.mobile, good[6]);
assert.equal(pl.phone_consent, 'نعم'); assert.equal(pl.consent, 'نعم'); assert.equal(pl.show_phone, 'نعم');
assert.equal(pl.working_hours, good[9]);
assert.equal(pl.data_source, good[10]);

assert.equal(pl.category, 'food-restaurants'); // slug, not label
assert.equal(pl.desc, good[5] + ' [phone-consent:yes]');
assert.equal(pl.address_text, good[4]);
assert.equal(pl.name_ar, good[0]);
assert.equal(pl.subcategory, 'المخابز');
assert.equal(pl.area_id, 'v016'); assert.equal(pl.village_id, 'v016');
assert.equal(pl.phone_number, good[6]);
assert.equal(pl.hours, good[9]); assert.equal(pl.source, good[10]);
// Simulated drifted RPC: retains ONLY known English keys, drops Arabic.
const EN = ['name','name_ar','category','category_slug','category_label',
  'specialty','subcategory','area','area_id','village_id','area_label',
  'address','address_text','description','desc','phone','phone_number',
  'consent_publish_phone','publish_phone','website','website_url',
  'facebook','facebook_url','working_hours','hours','data_source','source','notes'];
const stored = Object.fromEntries(Object.entries(pl).filter(([k]) => EN.includes(k)));
assert.equal(stored.desc, good[5] + ' [phone-consent:yes]');
assert.equal(stored.category, 'food-restaurants');
assert.equal(stored.address_text, good[4]);
assert.equal(stored.phone_number, good[6]);
assert.equal(stored.area_id, 'v016');
// Non-Facebook website: website field only, never facebook/combined.
const site = [...good]; site[0]='ارتكس مثال'; site[6]='0402382543';
site[8]='https://artex-egypt.com';
r = validateImport([H, site], ctx);
assert.equal(r.valid, 1, JSON.stringify(r.rows[0].errors));
assert.equal(r.rows[0].payload.website, 'https://artex-egypt.com');
assert.equal(r.rows[0].payload.website_url, 'https://artex-egypt.com');
assert.equal(r.rows[0].payload['الموقع الإلكتروني'], 'https://artex-egypt.com');
assert.equal(r.rows[0].payload.facebook, undefined);
assert.equal(r.rows[0].payload.facebook_url, undefined);
assert.equal(r.rows[0].payload['الموقع أو صفحة فيسبوك'], undefined);
// Website column header maps too (file with الموقع الإلكتروني instead).
const H2 = [...H]; H2[8] = 'الموقع الإلكتروني';
r = validateImport([H2, site], ctx);
assert.equal(r.valid, 1, JSON.stringify(r.rows[0].errors));
assert.equal(r.rows[0].payload.website, 'https://artex-egypt.com');
// Facebook page: facebook field + combined Arabic key, no website.
const fb = [...good]; fb[0]='صفحة مثال'; fb[6]='01055550000';
fb[8]='https://www.facebook.com/example.page';
r = validateImport([H, fb], ctx);
assert.equal(r.valid, 1, JSON.stringify(r.rows[0].errors));
assert.equal(r.rows[0].payload.facebook_url, fb[8]);
assert.equal(r.rows[0].payload['الموقع أو صفحة فيسبوك'], fb[8]);
assert.equal(r.rows[0].payload.website, undefined);

// slug + village id + free specialty -> أخرى + اكتب التخصص
const free = [...good]; free[0] = 'ورشة الحدادة الحديثة'; free[1] = 'maintenance-crafts';
free[2] = 'تشكيل معادن بالليزر'; free[3] = 'v041'; free[6] = '01155554444';
r = validateImport([H, free], ctx);
assert.equal(r.valid, 1);
assert.equal(r.rows[0].payload['التخصص'], 'أخرى');
assert.equal(r.rows[0].payload['اكتب التخصص'], 'تشكيل معادن بالليزر');

// duplicates: directory name, directory phone (other format), request name,
// request phone, within-file name and phone
const dupDirName = [...good]; dupDirName[0] = 'صيدلية د/اسماء عبيد'; dupDirName[6] = '01255554444';
const dupDirPhone = [...good]; dupDirPhone[0] = 'نشاط آخر تماماً'; dupDirPhone[6] = '+201012345678';
const dupReq = [...good]; dupReq[0] = 'محل قائم'; dupReq[6] = '01555554444';
const dupReqPhone = [...good]; dupReqPhone[0] = 'نشاط ثالث'; dupReqPhone[6] = '01098765432';
r = validateImport([H, good, [...good], dupDirName, dupDirPhone, dupReq, dupReqPhone], ctx);
assert.equal(r.valid, 1);
assert.equal(r.duplicates, 5, JSON.stringify(r.rows.map(x => x.dupReasons)));

// validation errors: short description, bad consent, unknown sector/area,
// specialty of another sector, missing source, javascript: URL
const bad = [...good]; bad[0] = 'نشاط ناقص'; bad[5] = 'قصير'; bad[7] = 'ربما';
bad[1] = 'قطاع وهمي'; bad[3] = 'مكان وهمي'; bad[10] = ''; bad[8] = 'javascript:alert(1)';
r = validateImport([H, bad], ctx);
assert.equal(r.invalid, 1); assert.ok(r.rows[0].errors.length >= 5);
const cross = [...good]; cross[2] = 'الصيدليات'; // health specialty under food
r = validateImport([H, cross], ctx);
assert.equal(r.invalid, 1); assert.match(r.rows[0].errors.join(), /يتبع قطاع/);

// missing mandatory header + row cap are fatal, nothing imported
r = validateImport([H.slice(0, 5), good.slice(0, 5)], ctx);
assert.match(r.fatal, /أعمدة إلزامية مفقودة/);
r = validateImport([H, ...Array.from({ length: 501 }, () => good)], ctx);
assert.match(r.fatal, /الحد الأقصى 500/);

// CSV: BOM + semicolon delimiter (Arabic Excel) + quoted field
const csv = '\uFEFF' + H.join(';') + '\n' +
  good.map(v => v.includes(';') || v.includes(',') ? '"' + v + '"' : v).join(';');
r = validateImport(parseCSV(csv), ctx);
assert.equal(r.valid, 1, JSON.stringify(r));

// XLSX: the client-generated custom template parses; example row is valid
// (no committed .xlsx lives in the repo — the template is built in-browser)
const buf = buildTemplateXLSX(cats, villages);
const table = await parseXLSX(buf.buffer.slice(buf.byteOffset, buf.byteOffset + buf.byteLength));
assert.equal(table[0][0], 'اسم النشاط*');
r = validateImport(table, { cats, villages, directory: [], requests: [] });
assert.equal(r.fatal, null);
assert.equal(r.rows.length, 1);
assert.equal(r.valid, 1, JSON.stringify(r.rows[0].errors));
assert.equal(r.rows[0].payload['القطاع'], 'health-medical');

// Client-generated template round-trips through the parser.
const gen = buildTemplateXLSX(cats, villages);
const genTable = await parseXLSX(gen.buffer.slice(gen.byteOffset, gen.byteOffset + gen.byteLength));
assert.equal(genTable[0][0], 'اسم النشاط*');
r = validateImport(genTable, { cats, villages, directory: [], requests: [] });
assert.equal(r.valid, 1, JSON.stringify(r.rows[0].errors));

// facebook-only: no phone + business Facebook is valid; consent defaults لا
const fbOnly = [...good]; fbOnly[0]='مكتب النائب مثال'; fbOnly[6]=''; fbOnly[7]='';
fbOnly[8]='https://www.facebook.com/example.mp';
r = validateImport([H, fbOnly], ctx);
assert.equal(r.valid, 1, JSON.stringify(r.rows[0].errors));
assert.equal(r.rows[0].payload['رقم هاتف النشاط'], undefined);
assert.equal(r.rows[0].payload['موافقة نشر رقم الهاتف'], 'لا');
// neither phone nor facebook -> invalid; deltawy page does not count
const neither = [...fbOnly]; neither[0]='نشاط بلا تواصل'; neither[8]='';
r = validateImport([H, neither], ctx); assert.equal(r.invalid, 1);
const deltawy = [...fbOnly]; deltawy[0]='نشاط دلتاوي'; deltawy[8]='https://www.facebook.com/deltawyNet';
r = validateImport([H, deltawy], ctx); assert.equal(r.invalid, 1);
// duplicate facebook within file
r = validateImport([H, fbOnly, [...fbOnly]], ctx);
assert.equal(r.valid, 1); assert.equal(r.duplicates, 1);

console.log('test_import_core: all passed');
