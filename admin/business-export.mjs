import { csv,json,xlsx,filename } from './business-export-formats.mjs';
const types={csv:'text/csv;charset=utf-8',json:'application/json;charset=utf-8',xlsx:'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'};
const number=new Intl.NumberFormat('ar-EG-u-nu-latn');
export function mount({sb,base,filters,canExport}){
 const find=id=>document.getElementById(id),button=find('b-export-open'),dialog=find('b-export'),scope=find('b-export-scope'),format=find('b-export-format'),msg=find('b-export-count'),download=find('b-export-download');
 const url=new URL('/functions/v1/business-export',base);
 if(url.protocol!=='https:')throw Error('HTTPS required');
 let generation=0,pending=null,params=null,check=0;
 const clear=()=>{check++;button.hidden=true;if(dialog.open)dialog.close();generation++;params=null;pending=null;};
 async function call(action,params={}){
  const {data}=await sb.auth.getSession();const token=data?.session?.access_token;
  if(!token)throw Error('sign_in_required');
  const res=await fetch(url,{method:'POST',headers:{Authorization:`Bearer ${token}`,'Content-Type':'application/json'},body:JSON.stringify({action,...params}),cache:'no-store',redirect:'error',credentials:'omit',signal:AbortSignal.timeout(14000)});
  const result=await res.json();if(!res.ok)throw Error(result.error??'unavailable');return result;
 }
 const status=s=>{msg.textContent=s;};
 const showError=e=>{status(['sign_in_required','admin_required'].includes(e.message)?'التصدير للمسؤولين المصرّح لهم فقط.':'تعذر تجهيز التصدير. جرّب مرة أخرى أو تواصل مع مسؤول الدليل.');};
 async function preview(notice=''){
  const seq=++generation;pending=null;download.disabled=true;
  params={scope:scope.value,filters:scope.value==='filtered'?filters():{}};
  status(`${notice}جارٍ حساب عدد السجلات…`);
  try{
   const snap=await call('preview',params);if(!dialog.open||seq!==generation)return;
   pending=snap;download.disabled=!snap.total;status(snap.total?`${notice}عدد السجلات قبل التنزيل: ${number.format(snap.total)}`:`${notice}لا توجد سجلات مطابقة.`);
  }catch(e){if(dialog.open&&seq===generation)showError(e);}
 }
 async function route(isBusiness){
  if(!isBusiness){clear();return;}
  const seq=++check;
  // Visibility follows the admin role (owner/editor); the function still
  // authorizes every preview/download server-side. Previously the button
  // stayed hidden unless the access call succeeded, so any function
  // outage silently removed export for the owner.
  button.hidden=!(canExport&&canExport());
  try{const r=await call('access');if(seq===check&&r.authorized!==true)button.hidden=true;}catch{/* keep role-based visibility; errors surface on use */}
 }
 button.addEventListener('click',()=>{scope.value='all';format.value='xlsx';dialog.showModal();preview();});
 scope.addEventListener('change',()=>preview());
 dialog.addEventListener('close',()=>{generation++;pending=null;params=null;});
 download.addEventListener('click',async()=>{
  if(!pending||download.disabled)return;
  const seq=++generation,ext=format.value;download.disabled=true;scope.disabled=true;format.disabled=true;
  try{
   const s=await call('download',{...params,revision:pending.revision,total:pending.total});
   if(!dialog.open||seq!==generation)return;
   const content=({csv,json,xlsx})[ext](s),blob=content instanceof Blob?content:new Blob([content],{type:types[ext]});
   const href=URL.createObjectURL(blob),a=document.createElement('a');a.href=href;a.download=filename(s,ext);document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(href),30000);
   status(`تم تجهيز ${number.format(s.total)} سجل للتنزيل.`);download.disabled=false;
  }catch(e){if(dialog.open&&seq===generation){if(e.message==='preview_changed')await preview('تغيّرت بيانات الدليل. ');else{showError(e);download.disabled=false;}}}
  finally{scope.disabled=false;format.disabled=false;}
 });
 return {route,clear};
}
