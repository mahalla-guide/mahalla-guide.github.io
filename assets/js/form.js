(function(){'use strict';
var d=document,root=d.getElementById('intake');if(!root)return;
var S={send:'إرسال الطلب',sending:'جارٍ الإرسال…',req:'هذا الحقل مطلوب',url:'أدخل رابطاً صحيحاً يبدأ بـ http:// أو https://',tel:'أدخل رقم هاتف صحيحاً',min:function(n){return 'الحد الأدنى '+n+' أحرف'},fix:'صحّح الحقول المحددة ثم أعد المحاولة.',ok:'تم استلام طلبك',okt:'أُرسل طلبك إلى المراجعة. لا يُنشر أي نشاط قبل مراجعته واعتماده. احتفظ برقم الطلب:',fail:'تعذر إرسال الطلب. تحقق من الاتصال وحاول مرة أخرى. بياناتك ما زالت في النموذج.',wait:'انتظر قليلاً قبل إرسال طلب آخر.',off:'استقبال الطلبات غير مفعّل بعد في هذا الدليل، فلم يُرسل شيء. حاول لاحقاً.',cfg:'تعذر تحميل إعدادات النموذج.',pick:'اختر',again:'إرسال طلب آخر'};
function el(t,a,c){var e=d.createElement(t);if(a)for(var k in a){if(k==='text')e.textContent=a[k];else e.setAttribute(k,a[k])}(c||[]).forEach(function(x){e.appendChild(x)});return e}
Promise.all([fetch('../data/settings.json').then(function(r){return r.json()}),fetch('../data/forms.json').then(function(r){return r.json()})]).then(function(a){init(a[0].intake||{},a[1].add)}).catch(function(){root.appendChild(el('p',{'class':'notice',role:'alert',text:S.cfg}))});
function init(cfg,fields){
 var form=el('form',{novalidate:''}),C={},W={};
 var honey=el('input',{type:'text',name:'_honey',tabindex:'-1',autocomplete:'off','aria-hidden':'true',style:'position:absolute;inset-inline-start:-9999px;width:1px;height:1px;opacity:0'});form.appendChild(honey);
 fields.forEach(function(f){
  var w=el('div',{style:'margin-bottom:16px'}),id='fld-'+f.name,c;
  if(f.type==='checkbox'){c=el('input',{type:'checkbox',id:id,style:'width:auto;min-height:0;margin-inline-end:8px'});w.appendChild(el('label',{'for':id,style:'display:flex;align-items:flex-start'},[c,el('span',{text:f.label+(f.required?' *':'')})]));}
  else{w.appendChild(el('label',{'for':id,text:f.label+(f.required?' *':''),style:'display:block;font-size:14px;margin-bottom:2px'}));
   if(f.type==='textarea')c=el('textarea',{id:id,rows:'4',style:'width:100%;font:inherit;border:1px solid var(--line);border-radius:4px;padding:9px 10px;background:var(--bg);color:var(--ink)'});
   else if(f.type==='select'){c=el('select',{id:id});c.appendChild(el('option',{value:'',text:S.pick}));f.options.forEach(function(o){c.appendChild(el('option',{value:o.v,text:o.t}))})}
   else{c=el('input',{id:id,type:f.type==='tel'?'tel':f.type==='url'?'url':'text'});if(f.type!=='text')c.setAttribute('dir','ltr')}
   if(f.max)c.setAttribute('maxlength',f.max);w.appendChild(c);
   if(f.help)w.appendChild(el('div',{text:f.help,style:'font-size:12px;color:var(--mute)'}));}
  w.appendChild(el('div',{'class':'err',role:'alert',style:'color:var(--bad);font-size:13px'}));
  C[f.name]=c;W[f.name]=w;form.appendChild(w)});
 function val(f){var c=C[f.name];return f.type==='checkbox'?(c.checked?'نعم':''):c.value.trim()}
 function check(f){var v=val(f);if(f.required&&!v)return S.req;if(!v)return '';
  if(f.type==='url'&&!/^https?:\/\/[^\s.]+\.[^\s]{2,}$/i.test(v))return S.url;
  if(f.type==='tel'&&!/^\+?[\d\s\-()]{7,20}$/.test(v))return S.tel;
  if(f.min&&v.length<f.min)return S.min(f.min);return ''}
 function err(f,m){W[f.name].querySelector('.err').textContent=m;if(m)C[f.name].setAttribute('aria-invalid','true');else C[f.name].removeAttribute('aria-invalid')}
 var st=el('div',{role:'status','aria-live':'polite'}),btn=el('button',{'class':'btn pri',type:'submit',text:S.send});
 form.appendChild(btn);form.appendChild(st);root.appendChild(form);
 function endpoint(){if(cfg.provider==='supabase'&&cfg.supabase_url&&cfg.supabase_anon_key)return cfg.supabase_url.replace(/\/$/,'')+'/rest/v1/rpc/submit_request';if(cfg.provider==='formsubmit'&&cfg.receiver_email)return (cfg.endpoint_template||'').replace('{email}',encodeURIComponent(cfg.receiver_email));if(cfg.provider==='test'&&cfg.endpoint)return cfg.endpoint;return ''}
 form.addEventListener('submit',function(ev){ev.preventDefault();st.textContent='';st.className='';
  var first=null,bad=0;fields.forEach(function(f){var m=check(f);err(f,m);if(m){bad++;if(!first)first=C[f.name]}});
  if(bad){st.className='notice';st.textContent=S.fix;first.focus();return}
  if(honey.value){done('SPAM-DROP');return}
  var ep=endpoint();if(!ep){st.className='notice';st.textContent=S.off;return}
  var last=0;try{last=+(localStorage.getItem('mg-last-submit')||0)}catch(e){}
  if(Date.now()-last<(cfg.cooldown_seconds||30)*1000){st.className='notice';st.textContent=S.wait;return}
  var ref='MG-'+new Date().toISOString().slice(0,10).replace(/-/g,'')+'-'+Math.random().toString(36).slice(2,7).toUpperCase();
  var body={'رقم الطلب':ref,'نوع الطلب':'إضافة نشاط'};fields.forEach(function(f){var v=val(f);if(v)body[f.label]=v});
  body['وقت الإرسال']=new Date().toISOString();body['الصفحة']=location.href.split('?')[0];
  var hd={'Content-Type':'application/json','Accept':'application/json'},pay=body;
  if(cfg.provider==='supabase'){hd.apikey=cfg.supabase_anon_key;hd.Authorization='Bearer '+cfg.supabase_anon_key;pay={p_payload:body,p_source:cfg.source_tag||'mahalla-guide-web-form'}}
  btn.disabled=true;btn.textContent=S.sending;
  fetch(ep,{method:'POST',headers:hd,body:JSON.stringify(pay)}).then(function(r){return r.json().catch(function(){return {}}).then(function(j){if(!r.ok||j.success===false||j.success==='false'||j.ok===false)throw new Error(r.status);return j})}).then(function(j){try{localStorage.setItem('mg-last-submit',String(Date.now()))}catch(e){}done((j&&j.request_no)||ref)}).catch(function(){btn.disabled=false;btn.textContent=S.send;st.className='notice';st.setAttribute('role','alert');st.textContent=S.fail})});
 function done(ref){form.hidden=true;root.appendChild(el('div',{'class':'notice',role:'status'},[el('b',{text:S.ok}),el('p',{text:S.okt}),el('p',{},[el('b',{dir:'ltr',text:ref})])]))}
}})();
