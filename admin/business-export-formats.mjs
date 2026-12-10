/* Format-specific rendering of one authorized, counted snapshot. No network access. */
const esc=x=>String(x).replace(/[\u0000-\u0008\u000B\u000C\u000E-\u001F\uFFFE\uFFFF]/gu,'\uFFFD').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;').replace(/'/g,'&#39;');
const enc=new TextEncoder();
const preferences=['id','name_ar','name_en','category_slug','subcategory_slug','description','contact.phone','contact.whatsapp','contact.email','contact.website','location.address_text','location.city','location.governorate','location.village_id','location.district_id','location.coordinates.lat','location.coordinates.lon','verification_status','featured','logo','photo','contact.facebook','created_at','updated_at'];
function flatten(record,prefix='',out=new Map()){
 for(const [k,v] of Object.entries(record)){
  const path=prefix+k;
  if(v!==null&&typeof v==='object'&&!Array.isArray(v)&&Object.keys(v).length)flatten(v,path+'.',out);else out.set(path,v);
 }
 return out;
}
function table(s){
 if(!Array.isArray(s.records)||s.records.length!==s.total)throw Error('Invalid export snapshot');
 const rows=s.records.map(r=>flatten(r));const keys=new Set(rows.flatMap(r=>Array.from(r.keys())));
 const cols=[...preferences.filter(x=>keys.delete(x)),...Array.from(keys).sort()];
 if(!cols.length)cols.push('id');return [cols,...rows.map(r=>cols.map(k=>r.get(k)))];
}
const text=x=>x===undefined||x===null?'':typeof x==='object'?JSON.stringify(x):String(x);
const csvLiteral=x=>typeof x==='string'&&(/^[\s\uFEFF]*[=+\-@]/u.test(x)||/^[\t\r\n]/.test(x))?"'"+x:text(x);
const quote=x=>'"'+csvLiteral(x).replaceAll('"','""')+'"';
export function csv(s){return '\uFEFF'+table(s).map(row=>row.map(quote).join(',')).join('\r\n')+'\r\n';}
export function json(s){if(s.records.length!==s.total)throw Error('Invalid export snapshot');return JSON.stringify(s,null,2)+'\n';}
export const filename=(s,ext)=>`mahalla-businesses-${s.scope}-${new Date(s.generated_at).toISOString().replace(/[-:]/g,'').slice(0,15)}Z.${ext}`;
const crcTable=Array.from({length:256},(_,i)=>{let x=i;for(let j=0;j<8;j++)x=(x>>>1)^((x&1)?0xedb88320:0);return x;});
function crc(b){let x=0xffffffff;for(const c of b)x=(x>>>8)^crcTable[(x^c)&255];return (x^0xffffffff)>>>0;}
function zip(files){
 const entries=[],parts=[];let offset=0;
 for(const [path,value] of Object.entries(files)){
  const name=enc.encode(path),buf=enc.encode(value),header=new Uint8Array(30+name.length),v=new DataView(header.buffer);const sum=crc(buf);
  v.setUint32(0,0x04034b50,true);v.setUint16(4,20,true);v.setUint16(12,33,true);v.setUint32(14,sum,true);v.setUint32(18,buf.length,true);v.setUint32(22,buf.length,true);v.setUint16(26,name.length,true);header.set(name,30);entries.push({name,offset,size:buf.length,sum});parts.push(header,buf);offset+=header.length+buf.length;
 }
 const central=offset;for(const e of entries){const header=new Uint8Array(46+e.name.length),v=new DataView(header.buffer);
  v.setUint32(0,0x02014b50,true);v.setUint16(4,20,true);v.setUint16(6,20,true);v.setUint16(14,33,true);v.setUint32(16,e.sum,true);v.setUint32(20,e.size,true);v.setUint32(24,e.size,true);v.setUint16(28,e.name.length,true);v.setUint32(42,e.offset,true);header.set(e.name,46);parts.push(header);offset+=header.length;
 }
 const end=new Uint8Array(22),v=new DataView(end.buffer);v.setUint32(0,0x06054b50,true);v.setUint16(8,entries.length,true);v.setUint16(10,entries.length,true);v.setUint32(12,offset-central,true);v.setUint32(16,central,true);
 return new Blob([...parts,end],{type:'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'});
}
const sheetns='http://schemas.openxmlformats.org/spreadsheetml/2006/main';
const relns='http://schemas.openxmlformats.org/officeDocument/2006/relationships';
const pkgns='http://schemas.openxmlformats.org/package/2006/relationships';
const header='<?xml version="1.0" encoding="UTF-8" standalone="yes"?>';
const letter=n=>n<26?String.fromCharCode(65+n):letter(Math.floor(n/26)-1)+letter(n%26);
function sheet(matrix){return header+`<worksheet xmlns="${sheetns}"><sheetViews><sheetView workbookViewId="0" rightToLeft="1"><pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews><cols>
<col min="1" max="1" width="15" customWidth="1"/><col min="2" max="${Math.max(2,matrix[0].length)}" width="24" customWidth="1"/></cols><sheetData>`+matrix.map((r,i)=>`<row r="${i+1}">`+r.map((v,j)=>{
 const p=`${letter(j)}${i+1}`;
 if(v===undefined||v===null)return '';
 if(typeof v==='number')return `<c r="${p}"><v>${v}</v></c>`;
 if(typeof v==='boolean')return `<c r="${p}" t="b"><v>${Number(v)}</v></c>`;
 v=text(v);
 if(v.length>32767||/[\u0000-\u0008\u000B\u000C\u000E-\u001F\uFFFE\uFFFF]/u.test(v))throw Error('Excel cell exceeds supported text; use JSON');
 return `<c r="${p}" t="inlineStr"><is><t xml:space="preserve">${esc(v).replace(/_x([0-9a-fA-F]{4})_/g,'_x005F_x$1_').replace(/\r/g,'&#13;')}</t></is></c>`;
}).join('')+'</row>').join('')+`</sheetData>${matrix.length>1?`<autoFilter ref="A1:${letter(matrix[0].length-1)}${matrix.length}"/>`:''}</worksheet>`;}
export function xlsx(s){
 const matrix=table(s);if(matrix[0].length>16384||matrix.length>1048576)throw Error('Excel limit; use JSON');
 return zip({
  '[Content_Types].xml':header+`<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/><Override PartName="/xl/worksheets/sheet2.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/></Types>`,
  '_rels/.rels':header+`<Relationships xmlns="${pkgns}"><Relationship Id="rId1" Type="${relns}/officeDocument" Target="xl/workbook.xml"/></Relationships>`,
  'xl/workbook.xml':header+`<workbook xmlns="${sheetns}" xmlns:r="${relns}"><sheets><sheet name="الأنشطة" sheetId="1" r:id="rId1"/><sheet name="بيانات التصدير" sheetId="2" r:id="rId2"/></sheets></workbook>`,
  'xl/_rels/workbook.xml.rels':header+`<Relationships xmlns="${pkgns}"><Relationship Id="rId1" Type="${relns}/worksheet" Target="worksheets/sheet1.xml"/><Relationship Id="rId2" Type="${relns}/worksheet" Target="worksheets/sheet2.xml"/></Relationships>`,
  'xl/worksheets/sheet1.xml':sheet(matrix),
  'xl/worksheets/sheet2.xml':sheet([['وقت التصدير UTC','عدد السجلات','نطاق التصدير','معرّف لقطة البيانات'],[s.generated_at,s.total,s.scope,s.revision]])
 });
}
