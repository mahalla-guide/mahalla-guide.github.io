(function(){'use strict';
var d=document,root=d.getElementById('intake');if(!root)return;
var S={send:'إرسال الطلب',sending:'جارٍ الإرسال…',req:'هذا الحقل مطلوب',url:'أدخل رابطاً صحيحاً يبدأ بـ http:// أو https://',tel:'أدخل رقم هاتف صحيحاً',min:function(n){return 'الحد الأدنى '+n+' أحرف'},fix:'صحّح الحقول المحددة ثم أعد المحاولة.',ok:'تم استلام طلبك',oklead:'شكراً لك. وصل طلبك إلى القائم على الدليل وهو الآن قيد المراجعة.',statusLbl:'حالة الطلب',pending:'قيد المراجعة',refLbl:'رقم الطلب',copy:'نسخ الرقم',copied:'تم النسخ',keep:'احتفظ برقم الطلب لأي استفسار لاحق عنه.',nextT:'ماذا يحدث الآن؟',steps:['تصل بيانات نشاطك إلى القائم على الدليل.','يراجعها ويتحقق منها يدوياً قبل أي إدراج.','يُعتمد النشاط أو يُطلب استكمال بياناته أو يُرفض، ولا يُنشر أي نشاط تلقائياً.'],fail:'نعتذر، خدمة استقبال الطلبات غير متاحة مؤقتاً. يرجى المحاولة مرة أخرى لاحقاً.',mailLate:'تم استلام طلبك بنجاح، وهو قيد المراجعة. قد يتأخر إشعار التأكيد بسبب مشكلة مؤقتة في خدمة البريد.',wait:'انتظر قليلاً قبل إرسال طلب آخر.',off:'استقبال الطلبات غير مفعّل بعد في هذا الدليل، فلم يُرسل شيء. حاول لاحقاً.',cfg:'تعذر تحميل إعدادات النموذج.',pick:'اختر',reqNote:'الحقول المعلّمة بـ * إلزامية، ولن يُرسل الطلب قبل اكتمالها.',pickFirst:'اختر القطاع أولاً',contact:'أدخل هاتفاً أو بريداً صحيحاً',again:'إرسال طلب آخر',home:'العودة إلى الرئيسية'};
function el(t,a,c){var e=d.createElement(t);if(a)for(var k in a){if(k==='text')e.textContent=a[k];else e.setAttribute(k,a[k])}(c||[]).forEach(function(x){e.appendChild(x)});return e}
Promise.all([fetch('../data/settings.json').then(function(r){return r.json()}),fetch('../data/forms.json').then(function(r){return r.json()})]).then(function(a){init(a[0].intake||{},a[1].add)}).catch(function(){root.appendChild(el('p',{'class':'notice',role:'alert',text:S.cfg}))});
function init(cfg,fields){
 var form=el('form',{novalidate:''}),C={},W={},pendingRef=null,pendingTime=null;
 form.appendChild(el('p',{text:S.reqNote,style:'font-size:14px;margin-bottom:16px'}));
 var honey=el('input',{type:'text',name:'_honey',tabindex:'-1',autocomplete:'off','aria-hidden':'true',style:'position:absolute;inset-inline-start:-9999px;width:1px;height:1px;opacity:0'});form.appendChild(honey);
 fields.forEach(function(f){
  var w=el('div',{style:'margin-bottom:16px'}),id='fld-'+f.name,c;
  if(f.type==='checkbox'){c=el('input',{type:'checkbox',id:id,style:'width:auto;min-height:0;margin-inline-end:8px'});w.appendChild(el('label',{'for':id,style:'display:flex;align-items:flex-start'},[c,el('span',{text:f.label+(f.required?' *':'')})]));}
  else{w.appendChild(el('label',{'for':id,text:f.label+(f.required?' *':''),style:'display:block;font-size:14px;margin-bottom:2px'}));
   if(f.type==='textarea')c=el('textarea',{id:id,rows:'4',style:'width:100%;font:inherit;border:1px solid var(--line);border-radius:4px;padding:9px 10px;background:var(--bg);color:var(--ink)'});
   else if(f.type==='select'){c=el('select',{id:id});c.appendChild(el('option',{value:'',text:f.depends_on?S.pickFirst:S.pick}));(f.options||[]).forEach(function(o){c.appendChild(el('option',{value:o.v,text:o.t}))})}
   else{c=el('input',{id:id,type:f.type==='tel'?'tel':f.type==='url'?'url':'text'});if(f.type!=='text')c.setAttribute('dir','ltr')}
   if(f.max)c.setAttribute('maxlength',f.max);w.appendChild(c);
   if(f.help)w.appendChild(el('div',{text:f.help,style:'font-size:12px;color:var(--mute)'}));}
  w.appendChild(el('div',{'class':'err',role:'alert',style:'color:var(--bad);font-size:13px'}));
  C[f.name]=c;W[f.name]=w;form.appendChild(w)});
 fields.forEach(function(f){if(f.required)C[f.name].setAttribute('aria-required','true')});
 function refreshDeps(){fields.forEach(function(f){
   if(f.depends_on&&f.options_by){var parent=C[f.depends_on].value,cur=C[f.name].value;
     while(C[f.name].options.length)C[f.name].remove(0);
     C[f.name].appendChild(el('option',{value:'',text:parent?S.pick:S.pickFirst}));
     (f.options_by[parent]||[]).forEach(function(o){C[f.name].appendChild(el('option',{value:o.v,text:o.t}))});
     C[f.name].value=[].some.call(C[f.name].options,function(o){return o.value===cur})?cur:'';}
   if(f.required_if){var on=C[f.required_if.field].value===f.required_if.value;
     W[f.name].style.display=on?'':'none';if(!on){C[f.name].value='';err(f,'')}
     C[f.name].setAttribute('aria-required',on?'true':'false');}})}
 fields.forEach(function(f){C[f.name].addEventListener('change',function(){refreshDeps();err(f,check(f))});
   C[f.name].addEventListener('blur',function(){err(f,check(f))})});
 function val(f){var c=C[f.name];return f.type==='checkbox'?(c.checked?'نعم':''):c.value.trim()}
 function isReq(f){return f.required||(f.required_if&&C[f.required_if.field].value===f.required_if.value)}
 function check(f){var v=val(f);if(isReq(f)&&!v)return f.error||S.req;if(!v)return '';
  if(f.type==='url'&&!/^https?:\/\/[^\s.]+\.[^\s]{2,}$/i.test(v))return S.url;
  if(f.type==='tel'&&!/^\+?[\d\s\-()]{7,20}$/.test(v))return f.error||S.tel;
  if(f.name==='submitter_contact'&&!/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(v)&&!/^\+?[\d\s\-()]{7,20}$/.test(v))return f.error||S.contact;
  if(f.min&&v.length<f.min)return f.error||S.min(f.min);return ''}
 function err(f,m){W[f.name].querySelector('.err').textContent=m;if(m)C[f.name].setAttribute('aria-invalid','true');else C[f.name].removeAttribute('aria-invalid')}
 var st=el('div',{role:'status','aria-live':'polite'}),btn=el('button',{'class':'btn pri',type:'submit',text:S.send});
 form.appendChild(btn);form.appendChild(st);root.appendChild(form);
 refreshDeps();
 // Admin-added villages/hamlets (migration 010) join the area list
 // dynamically; static options remain the fallback on any failure.
 if(cfg.provider==='supabase'&&cfg.supabase_url&&cfg.supabase_anon_key&&C.location){
  fetch(cfg.supabase_url.replace(/\/$/,'')+'/rest/v1/admin_villages?select=id,name_ar,type&is_active=eq.true&order=name_ar.asc',
   {headers:{apikey:cfg.supabase_anon_key,Authorization:'Bearer '+cfg.supabase_anon_key}})
  .then(function(r){return r.ok?r.json():[]}).then(function(rows){
   var have={};[].forEach.call(C.location.options,function(o){have[o.value]=1});
   (rows||[]).forEach(function(v){if(v&&v.id&&!have[v.id])
    C.location.appendChild(el('option',{value:v.id,text:(v.type==='hamlet'?'عزبة ':'قرية ')+v.name_ar}))});
  }).catch(function(){});}
 function endpoint(){if(cfg.provider==='supabase'&&cfg.supabase_url&&cfg.supabase_anon_key)return cfg.supabase_url.replace(/\/$/,'')+'/rest/v1/rpc/submit_request';if(cfg.provider==='formsubmit'&&cfg.receiver_email)return (cfg.endpoint_template||'').replace('{email}',encodeURIComponent(cfg.receiver_email));if(cfg.provider==='test'&&cfg.endpoint)return cfg.endpoint;return ''}
 form.addEventListener('submit',function(ev){ev.preventDefault();st.textContent='';st.className='';
  var first=null,bad=0;fields.forEach(function(f){var m=check(f);err(f,m);if(m){bad++;if(!first)first=C[f.name]}});
  if(bad){st.className='notice';st.textContent=S.fix;first.focus();return}
  if(honey.value){done('SPAM-DROP');return}
  var ep=endpoint();if(!ep){st.className='notice';st.textContent=S.off;return}
  var last=0;try{last=+(localStorage.getItem('mg-last-submit')||0)}catch(e){}
  if(Date.now()-last<(cfg.cooldown_seconds||30)*1000){st.className='notice';st.textContent=S.wait;return}
  if(!pendingRef)pendingRef='MG-'+new Date().toISOString().slice(0,10).replace(/-/g,'')+'-'+Math.random().toString(36).slice(2,7).toUpperCase();var ref=pendingRef;
  var body={'رقم الطلب':ref,'نوع الطلب':'إضافة نشاط'};fields.forEach(function(f){var v=val(f);if(v)body[f.label]=v});
  if(!pendingTime)pendingTime=new Date().toISOString();body['وقت الإرسال']=pendingTime;body['الصفحة']=location.href.split('?')[0];
  var hd={'Content-Type':'application/json','Accept':'application/json'},pay=body;
  if(cfg.provider==='supabase'){hd.apikey=cfg.supabase_anon_key;hd.Authorization='Bearer '+cfg.supabase_anon_key;pay={p_payload:body,p_source:cfg.source_tag||'mahalla-guide-web-form'}}
  btn.disabled=true;btn.textContent=S.sending;
  var ac=('AbortController' in window)?new AbortController():null,tm=setTimeout(function(){if(ac)ac.abort()},20000);fetch(ep,{method:'POST',headers:hd,body:JSON.stringify(pay),signal:ac?ac.signal:undefined}).then(function(r){clearTimeout(tm);return r.json().catch(function(){return {}}).then(function(j){if(!r.ok||j.success===false||j.success==='false'||j.ok!==true||!j.request_no)throw new Error(r.status);return j})}).then(function(j){try{localStorage.setItem('mg-last-submit',String(Date.now()))}catch(e){}pendingRef=null;pendingTime=null;done(j.request_no,j.mail)}).catch(function(){btn.disabled=false;btn.textContent=S.send;st.className='notice';st.setAttribute('role','alert');st.textContent=S.fail})});
 function copyRef(t,b){function ok(){b.textContent=S.copied;setTimeout(function(){b.textContent=S.copy},2000)}
  if(navigator.clipboard&&navigator.clipboard.writeText){navigator.clipboard.writeText(t).then(ok,function(){legacy()})}else legacy();
  function legacy(){var ta=el('textarea',{style:'position:absolute;inset-inline-start:-9999px'});ta.value=t;d.body.appendChild(ta);ta.select();try{if(d.execCommand('copy'))ok()}catch(e){}d.body.removeChild(ta)}}
 function checkIcon(){var s=d.createElementNS('http://www.w3.org/2000/svg','svg');s.setAttribute('viewBox','0 0 24 24');s.setAttribute('width','22');s.setAttribute('height','22');s.setAttribute('aria-hidden','true');
  var p=d.createElementNS('http://www.w3.org/2000/svg','path');p.setAttribute('d','M4.5 12.6l5 5 10-11');p.setAttribute('fill','none');p.setAttribute('stroke','currentColor');p.setAttribute('stroke-width','2.4');p.setAttribute('stroke-linecap','round');p.setAttribute('stroke-linejoin','round');s.appendChild(p);return s}
 function done(ref,mail){form.hidden=true;
  var panel=el('div',{'class':'cfm',tabindex:'-1'});
  panel.appendChild(el('div',{'class':'cfm-head'},[el('span',{'class':'cfm-check'},[checkIcon()]),el('div',{},[el('h2',{text:S.ok}),el('p',{'class':'cfm-lead',text:S.oklead})])]));
  var copyBtn=el('button',{type:'button','class':'btn sm',text:S.copy});copyBtn.addEventListener('click',function(){copyRef(ref,copyBtn)});
  panel.appendChild(el('div',{'class':'cfm-meta'},[
   el('div',{},[el('span',{'class':'cfm-lbl',text:S.statusLbl}),el('span',{'class':'badge s',text:S.pending})]),
   el('div',{},[el('span',{'class':'cfm-lbl',text:S.refLbl}),el('span',{'class':'cfm-refrow'},[el('b',{dir:'ltr','class':'cfm-ref',text:ref}),copyBtn])])]));
  if(mail&&mail!=='connected'&&mail!=='recovering')panel.appendChild(el('p',{'class':'notice',role:'status',text:S.mailLate}));panel.appendChild(el('p',{'class':'cfm-note',text:S.keep}));
  panel.appendChild(el('h3',{text:S.nextT}));
  var ol=el('ol',{'class':'cfm-steps'});S.steps.forEach(function(t){ol.appendChild(el('li',{text:t}))});panel.appendChild(ol);
  var againBtn=el('button',{type:'button','class':'btn',text:S.again});
  againBtn.addEventListener('click',function(){panel.remove();form.reset();form.hidden=false;btn.disabled=false;btn.textContent=S.send;fields.forEach(function(f){err(f,'')});btn.focus()});
  panel.appendChild(el('div',{'class':'cfm-actions'},[againBtn,el('a',{'class':'btn ghost',href:'../',text:S.home})]));
  root.appendChild(panel);panel.scrollIntoView({behavior:'smooth',block:'start'});panel.focus()}
}})();
