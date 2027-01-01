// Excel/CSV import core for the admin dashboard («استيراد الأنشطة»).
// Pure logic, no DOM: parse .xlsx/.csv, map Arabic headers, validate each
// row against the mandatory submission schema, and flag duplicates against
// the published directory, existing requests (any status) and the file
// itself. The server (RPC import_requests, migration 009) re-validates;
// this module only gives Yusuf an honest preview before anything is sent.
//
// No external library: .xlsx is a zip of XML. We read the zip central
// directory and inflate entries with DecompressionStream('deflate-raw')
// (all modern browsers + Node 18+), then parse sharedStrings/sheet XML.

export const MAX_ROWS = 500;

export const COLUMNS = [
  { key: 'name', header: 'اسم النشاط', required: true },
  { key: 'sector', header: 'القطاع', required: true },
  { key: 'specialty', header: 'التخصص', required: true },
  { key: 'area', header: 'المنطقة', required: true },
  { key: 'address', header: 'العنوان بالتفصيل', required: true },
  { key: 'description', header: 'وصف مختصر', required: true },
  { key: 'phone', header: 'رقم هاتف النشاط', required: false },
  { key: 'consent', header: 'موافقة نشر الهاتف', required: false },
  { key: 'website', header: 'الموقع أو فيسبوك', required: false },
  { key: 'hours', header: 'مواعيد العمل', required: false },
  { key: 'source', header: 'مصدر البيانات', required: true },
  { key: 'notes', header: 'ملاحظات', required: false },
];

// Header aliases (normalized) so hand-made files still map.
const ALIASES = {
  name: ['اسم النشاط', 'النشاط', 'business_name', 'name_ar', 'name'],
  sector: ['القطاع', 'sector', 'category_slug', 'category'],
  specialty: ['التخصص', 'التصنيف الفرعي', 'specialty', 'subcategory'],
  area: ['المنطقة', 'القرية', 'area_id', 'village_id', 'area', 'location'],
  address: ['العنوان بالتفصيل', 'العنوان', 'address_text', 'address'],
  description: ['وصف مختصر', 'وصف مختصر للنشاط', 'الوصف', 'description', 'desc'],
  phone: ['رقم هاتف النشاط', 'رقم الهاتف', 'الهاتف', 'phone_number', 'business_phone', 'contact_phone', 'telephone', 'mobile', 'tel', 'phone'],
  consent: ['موافقة نشر الهاتف', 'موافقة نشر رقم الهاتف', 'نشر الهاتف', 'consent_publish_phone', 'publish_phone', 'phone_consent', 'publish_phone_consent', 'show_phone', 'phone_visible', 'consent'],
  website: ['الموقع الإلكتروني', 'الموقع أو فيسبوك', 'الموقع أو صفحة فيسبوك', 'الموقع', 'فيسبوك', 'website_url', 'facebook_url', 'website', 'facebook'],
  hours: ['مواعيد العمل', 'المواعيد', 'working_hours', 'hours'],
  source: ['مصدر البيانات', 'المصدر', 'source'],
  notes: ['ملاحظات', 'notes'],
};

export function normName(s) {
  return String(s ?? '')
    .normalize('NFKD').replace(/[\u064B-\u065F\u0670]/g, '')
    .replace(/[أإآ]/g, 'ا').replace(/ى/g, 'ي').replace(/ة/g, 'ه')
    .replace(/[ؤ]/g, 'و').replace(/[ئ]/g, 'ي')
    .toLowerCase().replace(/[\s\-_،,./()]+/g, '');
}

export function digits(s) {
  return String(s ?? '')
    .replace(/[٠-٩]/g, d => '٠١٢٣٤٥٦٧٨٩'.indexOf(d))
    .replace(/[۰-۹]/g, d => '۰۱۲۳۴۵۶۷۸۹'.indexOf(d))
    .replace(/\D/g, '');
}

// Same rule as publish_bridge.phone_key: +20 / 0020 / 0 writings compare equal.
export function phoneKey(s) {
  let d = digits(s);
  if (d.startsWith('0020')) d = d.slice(4);
  else if (d.startsWith('20') && d.length > 10) d = d.slice(2);
  return d.replace(/^0+/, '');
}

export function facebookKey(s) {
  const m = String(s ?? '').trim().toLowerCase()
    .match(/^(?:https?:\/\/)?(?:[a-z]{2}-[a-z]{2}\.|www\.|m\.)?facebook\.com\/(.+)$/);
  if (!m) return '';
  const path = m[1].replace(/[?#].*$/, '').replace(/\/+$/, '');
  if (!path || ['deltawynet'].includes(path)) return '';
  return 'facebook.com/' + path;
}

function clean(v) { return String(v ?? '').replace(/\s+/g, ' ').trim(); }

/* ---------- CSV ---------- */

export function parseCSV(text) {
  const src = String(text ?? '').replace(/^\uFEFF/, '');
  const firstLine = src.split(/\r\n|\r|\n/, 1)[0] || '';
  const delim = [';', '\t', ','].sort((a, b) =>
    firstLine.split(b).length - firstLine.split(a).length)[0];
  const rows = [];
  let row = [], field = '', quoted = false;
  for (let i = 0; i < src.length; i++) {
    const c = src[i];
    if (quoted) {
      if (c === '"') {
        if (src[i + 1] === '"') { field += '"'; i++; } else quoted = false;
      } else field += c;
    } else if (c === '"' && field === '') quoted = true;
    else if (c === delim) { row.push(field); field = ''; }
    else if (c === '\n' || c === '\r') {
      if (c === '\r' && src[i + 1] === '\n') i++;
      row.push(field); field = ''; rows.push(row); row = [];
    } else field += c;
  }
  if (field !== '' || row.length) { row.push(field); rows.push(row); }
  return rows;
}

/* ---------- XLSX (zip + XML, no library) ---------- */

async function inflate(bytes, method) {
  if (method === 0) return bytes;
  if (method !== 8) throw new Error('xlsx: unsupported compression ' + method);
  const stream = new Blob([bytes]).stream()
    .pipeThrough(new DecompressionStream('deflate-raw'));
  return new Uint8Array(await new Response(stream).arrayBuffer());
}

async function unzipEntries(buf) {
  const dv = new DataView(buf), u8 = new Uint8Array(buf);
  // End of central directory record (scan from the end, comment ≤ 64k).
  let eocd = -1;
  for (let i = buf.byteLength - 22; i >= Math.max(0, buf.byteLength - 66000); i--) {
    if (dv.getUint32(i, true) === 0x06054b50) { eocd = i; break; }
  }
  if (eocd < 0) throw new Error('xlsx: not a zip file');
  const count = dv.getUint16(eocd + 10, true);
  let off = dv.getUint32(eocd + 16, true);
  const entries = new Map();
  const dec = new TextDecoder();
  for (let n = 0; n < count; n++) {
    if (dv.getUint32(off, true) !== 0x02014b50) break;
    const method = dv.getUint16(off + 10, true);
    const compSize = dv.getUint32(off + 20, true);
    const nameLen = dv.getUint16(off + 28, true);
    const extraLen = dv.getUint16(off + 30, true);
    const commentLen = dv.getUint16(off + 32, true);
    const localOff = dv.getUint32(off + 42, true);
    const name = dec.decode(u8.subarray(off + 46, off + 46 + nameLen));
    // Local header: name/extra lengths may differ from central directory.
    const lNameLen = dv.getUint16(localOff + 26, true);
    const lExtraLen = dv.getUint16(localOff + 28, true);
    const dataStart = localOff + 30 + lNameLen + lExtraLen;
    entries.set(name, { method, bytes: u8.subarray(dataStart, dataStart + compSize) });
    off += 46 + nameLen + extraLen + commentLen;
  }
  return entries;
}

function xmlUnescape(s) {
  return String(s)
    .replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&quot;/g, '"')
    .replace(/&apos;/g, "'")
    .replace(/&#x([0-9a-fA-F]+);/g, (_, h) => String.fromCodePoint(parseInt(h, 16)))
    .replace(/&#(\d+);/g, (_, d) => String.fromCodePoint(parseInt(d, 10)))
    .replace(/&amp;/g, '&');
}

function textRuns(xml) { // concatenated <t>…</t> runs (rich text safe)
  let out = '';
  const re = /<t(?:\s[^>]*)?>([\s\S]*?)<\/t>/g;
  let m; while ((m = re.exec(xml))) out += xmlUnescape(m[1]);
  return out;
}

function colIndex(ref) { // "BC12" -> 54
  let n = 0;
  for (const ch of ref) {
    if (ch < 'A' || ch > 'Z') break;
    n = n * 26 + (ch.charCodeAt(0) - 64);
  }
  return n - 1;
}

export async function parseXLSX(arrayBuffer) {
  const entries = await unzipEntries(arrayBuffer);
  const dec = new TextDecoder();
  const read = async name => {
    const e = entries.get(name);
    if (!e) return null;
    return dec.decode(await inflate(e.bytes, e.method));
  };
  // Shared strings.
  const shared = [];
  const ssXml = await read('xl/sharedStrings.xml');
  if (ssXml) {
    const re = /<si>([\s\S]*?)<\/si>/g; let m;
    while ((m = re.exec(ssXml))) shared.push(textRuns(m[1]));
  }
  // Pick the data sheet: «الأنشطة»/«الاستيراد» if present, else first sheet.
  let sheetPath = 'xl/worksheets/sheet1.xml';
  const wb = await read('xl/workbook.xml');
  const rels = await read('xl/_rels/workbook.xml.rels');
  if (wb && rels) {
    const relMap = {};
    for (const m of rels.matchAll(/<Relationship[^>]*Id="([^"]+)"[^>]*Target="([^"]+)"/g))
      relMap[m[1]] = m[2];
    const sheets = [...wb.matchAll(/<sheet[^>]*name="([^"]+)"[^>]*r:id="([^"]+)"/g)]
      .map(m => ({ name: xmlUnescape(m[1]), target: relMap[m[2]] }));
    const pick = sheets.find(s => /الأنشطة|الاستيراد|import/i.test(s.name)) || sheets[0];
    if (pick && pick.target) {
      sheetPath = pick.target.startsWith('/')
        ? pick.target.slice(1)
        : 'xl/' + pick.target.replace(/^\.\//, '');
    }
  }
  const sheetXml = await read(sheetPath);
  if (!sheetXml) throw new Error('xlsx: sheet not found');
  const rows = [];
  for (const rm of sheetXml.matchAll(/<row[^>]*>([\s\S]*?)<\/row>/g)) {
    const cells = [];
    for (const cm of rm[1].matchAll(/<c\s+([^>]*)>([\s\S]*?)<\/c>|<c\s+([^>]*)\/>/g)) {
      const attrs = cm[1] || cm[3] || '', inner = cm[2] || '';
      const ref = (attrs.match(/r="([A-Z]+\d+)"/) || [])[1] || '';
      const type = (attrs.match(/t="([^"]+)"/) || [])[1] || 'n';
      let value = '';
      if (type === 'inlineStr') value = textRuns(inner);
      else {
        const v = (inner.match(/<v>([\s\S]*?)<\/v>/) || [])[1];
        if (v != null) {
          value = type === 's' ? (shared[parseInt(v, 10)] ?? '')
            : type === 'str' || type === 'e' ? xmlUnescape(v)
            : v; // number: keep raw, phone digits survive
        }
      }
      const idx = ref ? colIndex(ref) : cells.length;
      while (cells.length < idx) cells.push('');
      cells[idx] = value;
    }
    rows.push(cells);
  }
  return rows;
}

/* ---------- rows -> objects + validation ---------- */

export function headerMap(headerRow) {
  const byNorm = {};
  for (const [key, names] of Object.entries(ALIASES))
    for (const n of names) byNorm[normName(n)] = key;
  const map = {};
  (headerRow || []).forEach((h, i) => {
    const key = byNorm[normName(String(h).replace(/\*$/, ''))];
    if (key && map[key] == null) map[key] = i;
  });
  return map;
}

// ctx: { cats:[{slug,name_ar,subcategories:[{slug,name_ar}]}],
//        villages:[{id,name_ar}],
//        directory:[{id,name_ar,contact:{phone},location:{village_id}}],
//        requests:[{request_no,business_name,status,payload}] }
export function validateImport(table, ctx) {
  const result = { fatal: null, rows: [], valid: 0, invalid: 0, duplicates: 0 };
  if (!table || !table.length) { result.fatal = 'الملف فارغ.'; return result; }
  const map = headerMap(table[0]);
  const missing = COLUMNS.filter(c => c.required && map[c.key] == null)
    .map(c => c.header);
  if (missing.length) {
    result.fatal = 'أعمدة إلزامية مفقودة من الصف الأول: ' + missing.join('، ') +
      '. نزّل القالب المخصص واملأه كما هو.';
    return result;
  }
  const dataRows = table.slice(1)
    .map((cells, i) => ({ rowNum: i + 2, cells }))
    .filter(r => r.cells.some(c => clean(c) !== ''));
  if (dataRows.length > MAX_ROWS) {
    result.fatal = `الملف فيه ${dataRows.length} صف، والحد الأقصى ${MAX_ROWS} صف في المرة الواحدة. قسّم الملف.`;
    return result;
  }
  if (!dataRows.length) { result.fatal = 'لا توجد صفوف بيانات بعد صف العناوين.'; return result; }

  const sectorByNorm = {}, subOwner = {};
  for (const c of ctx.cats) {
    sectorByNorm[normName(c.slug)] = c;
    sectorByNorm[normName(c.name_ar)] = c;
    for (const s of c.subcategories || []) subOwner[normName(s.name_ar)] = { cat: c, sub: s };
  }
  const villageByNorm = {}, villageIds = new Set();
  for (const v of ctx.villages) {
    villageIds.add(v.id);
    villageByNorm[normName(v.name_ar)] = v;
    villageByNorm[normName('قرية ' + v.name_ar)] = v;
  }

  // Duplicate indexes: published directory + existing requests (any status).
  const dirNames = new Map(), dirPhones = new Map(), dirFb = new Map();
  for (const r of ctx.directory || []) {
    if (!dirNames.has(normName(r.name_ar))) dirNames.set(normName(r.name_ar), r.id);
    const pk = phoneKey(r.contact && r.contact.phone);
    if (pk && !dirPhones.has(pk)) dirPhones.set(pk, r.id);
    const fk = facebookKey(r.contact && (r.contact.facebook || r.contact.website));
    if (fk && !dirFb.has(fk)) dirFb.set(fk, r.id);
  }
  const reqNames = new Map(), reqPhones = new Map(), reqFb = new Map();
  for (const r of ctx.requests || []) {
    const p = r.payload || {};
    const nm = normName(r.business_name || p['اسم النشاط']);
    if (nm && !reqNames.has(nm)) reqNames.set(nm, r.request_no);
    const pk = phoneKey(p['رقم هاتف النشاط'] || p['رقم الهاتف'] || p.phone_number || p.business_phone || p.contact_phone || p.telephone || p.mobile || p.tel || p.phone);
    if (pk && !reqPhones.has(pk)) reqPhones.set(pk, r.request_no);
    const fk = facebookKey(p['الموقع أو صفحة فيسبوك'] || p['الموقع أو فيسبوك'] || p.facebook_url || p.facebook);
    if (fk && !reqFb.has(fk)) reqFb.set(fk, r.request_no);
  }
  const seenNames = new Map(), seenPhones = new Map(), seenNameArea = new Map(), seenFb = new Map();

  for (const { rowNum, cells } of dataRows) {
    const get = key => map[key] == null ? '' : clean(cells[map[key]]);
    const raw = {};
    for (const c of COLUMNS) raw[c.key] = get(c.key);
    const errors = [], dupReasons = [];

    if (raw.name.length < 2 || raw.name.length > 120)
      errors.push('اسم النشاط إلزامي (2–120 حرفاً)');
    if (/[<>]/.test(raw.name)) errors.push('اسم النشاط فيه رموز غير مسموحة');

    const sector = sectorByNorm[normName(raw.sector)];
    if (!sector) errors.push('القطاع غير معروف: «' + (raw.sector || 'فارغ') + '» — اختر من ورقة القطاعات في القالب');

    let specialty = '', specialtyFree = '';
    if (!raw.specialty) errors.push('التخصص إلزامي');
    else {
      const owner = subOwner[normName(raw.specialty)];
      if (owner && sector && owner.cat.slug !== sector.slug)
        errors.push(`التخصص «${raw.specialty}» يتبع قطاع «${owner.cat.name_ar}» لا القطاع المختار`);
      else if (owner) specialty = owner.sub.name_ar;
      else { specialty = 'أخرى'; specialtyFree = raw.specialty; }
    }

    let area = '';
    const areaNorm = normName(raw.area);
    if (raw.area === 'city-mahalla' || areaNorm === normName('مدينة المحلة الكبرى') ||
        areaNorm === normName('المحلة الكبرى') || areaNorm === normName('المدينة'))
      area = 'city-mahalla';
    else if (/^v\d+$/.test(raw.area) && villageIds.has(raw.area)) area = raw.area;
    else if (villageByNorm[areaNorm]) area = villageByNorm[areaNorm].id;
    else errors.push('المنطقة غير معروفة: «' + (raw.area || 'فارغة') + '» — مدينة المحلة الكبرى أو قرية من ورقة القرى في القالب');

    if (raw.address.length < 5) errors.push('العنوان بالتفصيل إلزامي (5 أحرف على الأقل)');
    if (raw.description.length < 20) errors.push('وصف مختصر إلزامي (20 حرفاً على الأقل)');

    const pk = raw.phone ? phoneKey(raw.phone) : '';
    const phoneOk = !!raw.phone && /^\+?[0-9][0-9 \-()]{6,19}$/.test(raw.phone) && pk.length >= 9 && pk.length <= 12;
    if (raw.phone && !phoneOk)
      errors.push('رقم هاتف النشاط يجب أن يكون صحيحاً');
    const fbKey = facebookKey(raw.website);
    if (!phoneOk && !fbKey)
      errors.push('يلزم رقم هاتف صحيح أو صفحة فيسبوك خاصة بالنشاط');

    let consent = 'لا';
    if (['نعم', 'yes', 'true', '1'].includes(raw.consent.toLowerCase())) consent = 'نعم';
    else if (['لا', 'no', 'false', '0'].includes(raw.consent.toLowerCase())) consent = 'لا';
    else if (phoneOk) errors.push('موافقة نشر الهاتف إلزامية عند وجود هاتف: نعم أو لا');
    if (!phoneOk) consent = 'لا';

    if (raw.website && !/^https?:\/\/[^\s]+\.[^\s]+$/.test(raw.website))
      errors.push('الموقع أو فيسبوك يجب أن يكون رابطاً كاملاً يبدأ بـ https://');
    if (raw.source.length < 3) errors.push('مصدر البيانات إلزامي (من أين جاءت هذه البيانات؟)');

    // Duplicates (only meaningful once name/phone/area parse).
    const nName = normName(raw.name);
    if (nName) {
      if (dirNames.has(nName)) dupReasons.push('اسم مطابق لنشاط منشور ' + dirNames.get(nName));
      if (reqNames.has(nName)) dupReasons.push('اسم مطابق لطلب قائم ' + reqNames.get(nName));
      if (seenNames.has(nName)) dupReasons.push('مكرر داخل الملف (صف ' + seenNames.get(nName) + ')');
    }
    if (pk) {
      if (dirPhones.has(pk)) dupReasons.push('رقم هاتف مطابق لنشاط منشور ' + dirPhones.get(pk));
      if (reqPhones.has(pk)) dupReasons.push('رقم هاتف مطابق لطلب قائم ' + reqPhones.get(pk));
      if (seenPhones.has(pk)) dupReasons.push('رقم هاتف مكرر داخل الملف (صف ' + seenPhones.get(pk) + ')');
    }
    if (fbKey) {
      if (dirFb.has(fbKey)) dupReasons.push('صفحة فيسبوك مطابقة لنشاط منشور ' + dirFb.get(fbKey));
      if (reqFb.has(fbKey)) dupReasons.push('صفحة فيسبوك مطابقة لطلب قائم ' + reqFb.get(fbKey));
      if (seenFb.has(fbKey)) dupReasons.push('صفحة فيسبوك مكررة داخل الملف (صف ' + seenFb.get(fbKey) + ')');
    }
    if (nName && area) {
      const k = nName + '|' + area;
      if (seenNameArea.has(k) && !seenNames.has(nName))
        dupReasons.push('نفس الاسم والمنطقة داخل الملف (صف ' + seenNameArea.get(k) + ')');
      if (!seenNameArea.has(k)) seenNameArea.set(k, rowNum);
    }
    if (nName && !seenNames.has(nName)) seenNames.set(nName, rowNum);
    if (pk && !seenPhones.has(pk)) seenPhones.set(pk, rowNum);
    if (fbKey && !seenFb.has(fbKey)) seenFb.set(fbKey, rowNum);

    // Dual-key payload: canonical Arabic keys (migration 009/013/025 +
    // publish_bridge KEYS) AND English aliases. The live import_requests
    // RPC has drifted before (2026-12-29: stored payloads stripped of
    // phone/address/description) and a drifted variant that rebuilds the
    // stored payload from English keys (name/category_label/area/phone/…)
    // silently drops every field it does not read, and stores the sector
    // slug where a label belongs. Sending both key sets, with
    // category_label carrying the Arabic label and category_slug the slug,
    // makes every field survive whichever RPC variant is live; the bridge
    // prefers the Arabic keys and maps a label back to its slug.
    // Consent marker in the description: the live import RPC drops
    // every consent key but keeps desc, so this is the only consent
    // signal that reliably reaches the publish bridge (which strips
    // it before publishing). «لا» is carried too, never assumed.
    const descMarked = raw.description + ' [phone-consent:' +
      (consent === 'نعم' ? 'yes' : 'no') + ']';
    const payload = errors.length ? null : {
      'اسم النشاط': raw.name,
      'القطاع': sector.slug,
      'التخصص': specialty,
      ...(specialtyFree ? { 'اكتب التخصص': specialtyFree } : {}),
      'المنطقة': area,
      'العنوان بالتفصيل': raw.address,
      'وصف مختصر للنشاط': descMarked,
      'وصف مختصر': descMarked,
      ...(phoneOk ? { 'رقم هاتف النشاط': raw.phone } : {}),
      'موافقة نشر رقم الهاتف': consent,
      'موافقة نشر الهاتف': consent,
      // Non-Facebook site goes in the website field only, never the
      // Facebook field; a Facebook page keeps the combined Arabic key
      // the RPC's facebook-only contact rule reads.
      ...(raw.website && fbKey ? { 'الموقع أو صفحة فيسبوك': raw.website,
                          'الموقع أو فيسبوك': raw.website } : {}),
      ...(raw.website && !fbKey ? { 'الموقع الإلكتروني': raw.website } : {}),
      ...(raw.hours ? { 'مواعيد العمل': raw.hours } : {}),
      'مصدر البيانات': raw.source,
      ...(raw.notes ? { 'ملاحظات الاستيراد': raw.notes,
                        'ملاحظات': raw.notes } : {}),
      name: raw.name,
      name_ar: raw.name,
      // category carries the slug (live RPC stores English desc/category);
      // category_label stays the Arabic label for display.
      category: sector.slug,
      category_slug: sector.slug,
      category_label: sector.name_ar,
      specialty: specialtyFree || specialty,
      subcategory: specialtyFree || specialty,
      area,
      area_id: area,
      ...(area.startsWith('v') ? { village_id: area } : {}),
      area_label: raw.area,
      address: raw.address,
      address_text: raw.address,
      description: descMarked,
      desc: descMarked,
      ...(phoneOk ? { phone: raw.phone, phone_number: raw.phone, business_phone: raw.phone, contact_phone: raw.phone, telephone: raw.phone, mobile: raw.phone, tel: raw.phone } : {}),
      consent_publish_phone: consent,
      publish_phone: consent,
      phone_consent: consent,
      publish_phone_consent: consent,
      consent_to_publish_phone: consent,
      show_phone: consent,
      phone_visible: consent,
      display_phone: consent,
      consent: consent,
      ...(raw.website && fbKey ? { facebook: raw.website,
                          facebook_url: raw.website } : {}),
      ...(raw.website && !fbKey ? { website: raw.website,
                          website_url: raw.website } : {}),
      ...(raw.hours ? { working_hours: raw.hours, hours: raw.hours } : {}),
      data_source: raw.source,
      source: raw.source,
      ...(raw.notes ? { notes: raw.notes } : {}),
    };
    const ok = !errors.length && !dupReasons.length;
    if (ok) result.valid++;
    else if (dupReasons.length && !errors.length) result.duplicates++;
    else result.invalid++;
    result.rows.push({ rowNum, raw, payload, errors, dupReasons, ok });
  }
  return result;
}

/* ---------- custom template generation (client-side .xlsx) ----------
   The template is built in the browser from the live sector/village
   data, so it can never go stale and no binary file lives in the repo.
   Minimal OOXML with inline strings + dropdown validations, zipped with
   stored (uncompressed) entries — Excel/LibreOffice open it natively,
   and parseXLSX above reads it back (round-trip tested). */

const CRC_TABLE = (() => {
  const t = new Uint32Array(256);
  for (let n = 0; n < 256; n++) {
    let c = n;
    for (let k = 0; k < 8; k++) c = c & 1 ? 0xEDB88320 ^ (c >>> 1) : c >>> 1;
    t[n] = c >>> 0;
  }
  return t;
})();
function crc32(bytes) {
  let c = 0xFFFFFFFF;
  for (const b of bytes) c = CRC_TABLE[(c ^ b) & 0xFF] ^ (c >>> 8);
  return (c ^ 0xFFFFFFFF) >>> 0;
}
function zipStore(files) { // [{name, text}] -> Uint8Array
  const enc = new TextEncoder(), chunks = [], central = [];
  let offset = 0;
  for (const f of files) {
    const name = enc.encode(f.name), data = enc.encode(f.text), crc = crc32(data);
    const local = new DataView(new ArrayBuffer(30));
    local.setUint32(0, 0x04034b50, true); local.setUint16(4, 20, true);
    local.setUint16(6, 0x0800, true); // UTF-8 names
    local.setUint32(14, crc, true);
    local.setUint32(18, data.length, true); local.setUint32(22, data.length, true);
    local.setUint16(26, name.length, true);
    chunks.push(new Uint8Array(local.buffer), name, data);
    const cen = new DataView(new ArrayBuffer(46));
    cen.setUint32(0, 0x02014b50, true); cen.setUint16(4, 20, true);
    cen.setUint16(6, 20, true); cen.setUint16(8, 0x0800, true);
    cen.setUint32(16, crc, true);
    cen.setUint32(20, data.length, true); cen.setUint32(24, data.length, true);
    cen.setUint16(28, name.length, true); cen.setUint32(42, offset, true);
    central.push(new Uint8Array(cen.buffer), name);
    offset += 30 + name.length + data.length;
  }
  const cenSize = central.reduce((n, c) => n + c.length, 0);
  const end = new DataView(new ArrayBuffer(22));
  end.setUint32(0, 0x06054b50, true);
  end.setUint16(8, files.length, true); end.setUint16(10, files.length, true);
  end.setUint32(12, cenSize, true); end.setUint32(16, offset, true);
  const all = [...chunks, ...central, new Uint8Array(end.buffer)];
  const out = new Uint8Array(all.reduce((n, c) => n + c.length, 0));
  let p = 0; for (const c of all) { out.set(c, p); p += c.length; }
  return out;
}
const xesc = s => String(s ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;')
  .replace(/>/g, '&gt;').replace(/"/g, '&quot;');
function sheetXml(rows, validations = '') {
  const colName = i => { let s = ''; i++; while (i) { s = String.fromCharCode(65 + (i - 1) % 26) + s; i = Math.floor((i - 1) / 26); } return s; };
  const body = rows.map((row, r) =>
    `<row r="${r + 1}">` + row.map((v, c) =>
      `<c r="${colName(c)}${r + 1}" t="inlineStr"><is><t xml:space="preserve">${xesc(v)}</t></is></c>`
    ).join('') + '</row>').join('');
  return `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetViews><sheetView workbookViewId="0" rightToLeft="1"/></sheetViews><sheetData>${body}</sheetData>${validations}</worksheet>`;
}

export function buildTemplateXLSX(cats, villages) {
  const headers = COLUMNS.map(c => c.header + (c.required ? '*' : ''));
  const example = ['مثال — احذف هذا الصف: صيدلية النور', 'الصحة والطب', 'الصيدليات',
    'مدينة المحلة الكبرى', 'شارع البحر، بجوار مستشفى المحلة العام',
    'صيدلية تخدم أهالي المنطقة وتوفر الأدوية ومستلزمات العناية اليومية.',
    '01000000000', 'نعم', 'https://www.facebook.com/example',
    'يومياً 9 صباحاً – 11 مساءً', 'زيارة ميدانية', ''];
  const areas = ['مدينة المحلة الكبرى', ...villages.map(v => v.name_ar).sort()];
  const dv = (range, list) =>
    `<dataValidation type="list" allowBlank="1" sqref="${range}"><formula1>"${xesc(list.join(','))}"</formula1></dataValidation>`;
  const validations = `<dataValidations count="3">` +
    dv('B2:B501', cats.map(c => c.name_ar)) +
    dv('D2:D501', areas) + dv('H2:H501', ['نعم', 'لا']) + '</dataValidations>';
  const instructions = [
    ['قالب استيراد الأنشطة — دليل المحلة الكبرى'], [],
    ['1) املأ ورقة «الأنشطة» فقط، صفاً لكل نشاط، واحذف صف المثال (الصف الثاني) قبل الرفع.'],
    ['2) الأعمدة المعلّمة بـ * إلزامية، ومنها مصدر البيانات. يلزم رقم هاتف صحيح أو صفحة فيسبوك خاصة بالنشاط، وموافقة نشر الهاتف (نعم/لا) إلزامية عند وجود هاتف.'],
    ['3) القطاع والمنطقة من القوائم المنسدلة أو كما في ورقتي «القطاعات» و«القرى» (يقبل الرمز أيضاً).'],
    ['4) التخصص من تخصصات القطاع أو تخصص حر يُسجَّل كما هو. المنطقة مدينة أو قرية محددة فقط.'],
    ['5) وصف مختصر 20 حرفاً على الأقل، ورقم الهاتف كاملاً بصفره الأول إن وُجد، أو رابط فيسبوك النشاط.'],
    ['6) الحد الأقصى 500 صف. المعاينة في اللوحة تعلّم المكرر والخاطئ، والاستيراد يدخل السليم كطلبات للمراجعة — لا نشر مباشر.'],
    ['7) لا تغيّر أسماء الأعمدة في الصف الأول ولا ترتيبها.'],
  ];
  const sectors = [['القطاع', 'الرمز', 'التخصصات'],
    ...cats.map(c => [c.name_ar, c.slug, (c.subcategories || []).map(s => s.name_ar).join('، ')])];
  const vil = [['المنطقة', 'الرمز', 'الوحدة المحلية'],
    ['مدينة المحلة الكبرى', 'city-mahalla', '—'],
    ...[...villages].sort((a, b) => a.name_ar.localeCompare(b.name_ar, 'ar'))
      .map(v => [v.name_ar, v.id, v.local_unit || ''])];
  const sheets = [
    { name: 'الأنشطة', xml: sheetXml([headers, example], validations) },
    { name: 'تعليمات', xml: sheetXml(instructions) },
    { name: 'القطاعات', xml: sheetXml(sectors) },
    { name: 'القرى', xml: sheetXml(vil) },
  ];
  const wbSheets = sheets.map((s, i) =>
    `<sheet name="${xesc(s.name)}" sheetId="${i + 1}" r:id="rId${i + 1}"/>`).join('');
  const wbRels = sheets.map((s, i) =>
    `<Relationship Id="rId${i + 1}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet${i + 1}.xml"/>`).join('');
  const overrides = sheets.map((s, i) =>
    `<Override PartName="/xl/worksheets/sheet${i + 1}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>`).join('');
  return zipStore([
    { name: '[Content_Types].xml', text: `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>${overrides}</Types>` },
    { name: '_rels/.rels', text: `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>` },
    { name: 'xl/workbook.xml', text: `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets>${wbSheets}</sheets></workbook>` },
    { name: 'xl/_rels/workbook.xml.rels', text: `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">${wbRels}</Relationships>` },
    ...sheets.map((s, i) => ({ name: `xl/worksheets/sheet${i + 1}.xml`, text: s.xml })),
  ]);
}
