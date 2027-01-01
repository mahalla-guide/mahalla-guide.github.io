(function(){'use strict';
/* Invite/recovery landing: Supabase email links return here with the
   session in the URL hash (#access_token=...&type=invite|recovery), which
   collides with the SPA hash router. Capture it before routing; the
   supabase client (detectSessionInUrl) consumes the tokens, then we show
   «تعيين كلمة المرور» instead of the dashboard. */
var AUTH_LANDING=(function(){
  var h=location.hash.replace(/^#/,'');
  if(h.indexOf('access_token=')<0&&h.indexOf('error=')<0)return null;
  var q={};h.split('&').forEach(function(kv){var i=kv.indexOf('=');if(i>0)q[kv.slice(0,i)]=decodeURIComponent(kv.slice(i+1).replace(/\+/g,' '))});
  if(q.type==='invite'||q.type==='recovery'||q.error)return q;
  return null;
})();
function cleanAuthHash(){try{history.replaceState(null,'',location.pathname+location.search)}catch(e){}}
var STATUSES=['جديد','قيد المراجعة','يحتاج استكمال','مرفوض','معتمد للنشر','تم النشر'];
var OPEN=[0,1,2];
var SKIP_KEYS=['رقم الطلب','نوع الطلب','الصفحة','وقت الإرسال','أقر بأن البيانات صحيحة، وأعلم أنها لا تُنشر قبل مراجعتها واعتمادها','name','name_ar','category','category_slug','category_label','specialty','subcategory','area','area_id','village_id','area_label','address','address_text','description','desc','phone','phone_number','business_phone','contact_phone','telephone','mobile','tel','consent_publish_phone','publish_phone','phone_consent','publish_phone_consent','consent_to_publish_phone','show_phone','phone_visible','display_phone','consent','website','website_url','facebook','facebook_url','working_hours','hours','data_source','source','notes'];
var CONFIRM_STATUS=['مرفوض','تم النشر'];
var PER=20,BPER=25;
var sb=null,rows=[],current=null,view='',loaded=false,businessExport=null;
var R={filter:-1,q:'',sort:'new',page:1,sel:{}};
var B={q:'',cat:'',area:'',ver:'',act:'',phone:'',coords:'',facebook:'',sort:'name',page:1};
var dir=null,dirP=null,dirOK=false,VMAP={};
var OV={},ovLoaded=false,ovError=false,beCurrent=null,bdCurrent=null;
/* roles (migration 008): owner/editor/reviewer/viewer. Server enforces;
   the UI only hides what the role cannot do. Pre-migration the RPC is
   missing and the single legacy admin keeps full access. */
var myRole='owner',myEmail='';
var ROLE_AR={owner:'المالك',editor:'محرر',reviewer:'مراجع',viewer:'مشاهد'};
function isOwner(){return myRole==='owner'}
function canEdit(){return myRole==='owner'||myRole==='editor'}
function canReview(){return canEdit()||myRole==='reviewer'}
function allowedStatuses(){return canEdit()?STATUSES:STATUSES.slice(0,4)}
function loadRole(){
  if(!sb||!sb.rpc)return;
  sb.rpc('current_admin_role').then(function(r){
    if(!r.error&&r.data){myRole=r.data}
    else if(!r.error&&!r.data){myRole='viewer'} /* signed in but no role: read-only */
    applyRole();
  }).catch(function(){applyRole()});
}
function applyRole(){
  $('nav-users').hidden=!isOwner();
  $('nav-import').hidden=!canEdit();
  var sr=$('s-role');if(sr)sr.textContent='الدور: '+(ROLE_AR[myRole]||myRole);
  [].forEach.call(document.querySelectorAll('.ctl-btn'),function(b){b.disabled=!canEdit()});
  if(view==='users'&&!isOwner())go('#/overview');
  if(view==='import'&&!canEdit())go('#/overview');
  if(view==='requests')renderRows();
  if(view==='businesses'){renderBiz();if(businessExport)businessExport.route(true)}
  if(view==='detail'&&current)openDetail(current);
}
function loadForms(){fetch('../data/forms.json').then(function(r){return r.json()}).then(function(f){(f.add||[]).forEach(function(x){if(x.options){var m={};x.options.forEach(function(o){m[o.v]=o.t});VMAP[x.label.replace(/\s*\*$/,'')]=m}});if(view==='detail'&&current&&!dirty())openDetail(current);else if(view==='requests')renderRows()}).catch(function(){})}
function vlabel(k,v){var m=VMAP[k];return m&&m[v]?m[v]:v}
var $=function(id){return document.getElementById(id)};
var dfmt,nfmt;
try{dfmt=new Intl.DateTimeFormat('ar-EG-u-nu-latn',{dateStyle:'medium',timeStyle:'short'})}catch(e){dfmt=null}
try{nfmt=new Intl.NumberFormat('ar-EG-u-nu-latn')}catch(e){nfmt=null}
function fdate(s){if(!s)return '—';try{return dfmt?dfmt.format(new Date(s)):s}catch(e){return s}}
function num(n){return nfmt?nfmt.format(n):String(n)}
function esc(s){var d=document.createElement('div');d.textContent=s==null?'':String(s);return d.innerHTML}
function norm(s){return String(s==null?'':s).toLowerCase().replace(/[\u064B-\u065F\u0670]/g,'').replace(/[أإآ]/g,'ا').replace(/ى/g,'ي').replace(/ة/g,'ه')}
function el(t,c,txt){var e=document.createElement(t);if(c)e.className=c;if(txt!=null)e.textContent=txt;return e}
function setMsg(id,t,ok){var e=$(id);if(!e)return;e.textContent=t||'';e.className='msg'+(t?(ok?' ok':' bad'):'');}
function toast(t,kind){var d=el('div','toast '+(kind||'ok'),t);$('toasts').appendChild(d);setTimeout(function(){d.remove()},kind==='bad'?6000:3500)}
function chip(si){return '<span class="st s'+(si<0?0:si)+'">'+esc(STATUSES[si]||'—')+'</span>'}
function sidx(s){return STATUSES.indexOf(s)}
function pay(r,key){var p=r.payload||{};if(p[key]!=null&&p[key]!=='')return p[key];
  var k=Object.keys(p).filter(function(x){return x.indexOf(key)>=0})[0];return k?p[k]:''}
var CAT_AR={'trade-shopping':'التجارة والتسوق','food-restaurants':'المطاعم والأغذية','health-medical':'الصحة والطب','education':'التعليم','professional-services':'الخدمات المهنية','maintenance-crafts':'الصيانة والحرف','automotive-transport':'السيارات والمواصلات','financial-services':'الخدمات المالية','public-services':'الخدمات العامة','events-entertainment':'المناسبات والترفيه','textiles-fabrics':'الغزل والنسيج والمنسوجات','agriculture-livestock':'الزراعة والثروة الحيوانية','industry-factories':'مصانع المحلة الكبرى'};
function catName(v){if(!v)return '—';if(dirOK&&dir.catBySlug[v])return dir.catBySlug[v].name_ar;if(CAT_AR[v])return CAT_AR[v];return vlabel('القطاع',v)}
function sectorOf(r){var p=(r&&r.payload)||{};return p['القطاع']||p.category_slug||p.category||p.category_label||''}

/* confirm dialog */
function confirmBox(title,body,okText){return new Promise(function(res){
  var d=$('dlg');
  if(!d.showModal){res(window.confirm(title+'\n'+body));return}
  $('dlg-t').textContent=title;$('dlg-b').textContent=body;$('dlg-ok').textContent=okText||'تأكيد';
  d.onclose=function(){res(d.returnValue==='ok')};d.returnValue='cancel';d.showModal();$('dlg-cancel').focus();
});}

/* auth + boot */
function init(){
  $('pw-toggle').addEventListener('click',function(){var i=$('login-pass'),s=i.type==='password';i.type=s?'text':'password';this.textContent=s?'إخفاء':'إظهار';this.setAttribute('aria-pressed',s)});
  fetch('config.json').then(function(r){return r.json()}).then(function(cfg){
    if(!cfg.supabase_url||!cfg.supabase_anon_key){setMsg('login-msg','إعدادات الاتصال غير مكتملة.');showLogin();return}
    sb=window.supabase.createClient(cfg.supabase_url,cfg.supabase_anon_key,{auth:{detectSessionInUrl:true}});
    sb.auth.onAuthStateChange(function(ev){if(ev==='SIGNED_OUT'){loaded=false;rows=[];if(businessExport)businessExport.clear();showLogin()}});
    return (cfg.business_export_enabled===true?import('./business-export.mjs?v=20261230-8').then(function(m){
      businessExport=m.mount({sb:sb,base:cfg.supabase_url,filters:function(){return {q:$('b-search').value.trim(),cat:B.cat,area:B.area,ver:B.ver,act:B.act,phone:B.phone,coords:B.coords,facebook:B.facebook}},records:function(scope){return bizExportRecords(scope)},canExport:function(){return canEdit()}});
    }).catch(function(){toast('تعذر تحميل واجهة تصدير الأنشطة','bad')}):Promise.resolve()).then(function(){return sb.auth.getSession()}).then(function(r){
      var session=r.data&&r.data.session;
      if(AUTH_LANDING){
        cleanAuthHash();
        if(session&&(AUTH_LANDING.type==='invite'||AUTH_LANDING.type==='recovery')){showSetPass(session);return}
        showLogin();setMsg('login-msg','رابط الدعوة غير صالح أو منتهي الصلاحية. اطلب من المالك إرسال دعوة جديدة.');return;
      }
      if(session){enter(session)}else{showLogin()}
    });
  }).catch(function(e){if(window.console)console.error('admin init',e);showLogin();setMsg('login-msg','تعذر تحميل الإعدادات. تحقق من الاتصال.')});
}
function showLogin(){$('app').hidden=true;$('view-setpass').hidden=true;$('view-login').hidden=false;document.title='تسجيل الدخول | دليل المحلة الكبرى';setTimeout(function(){$('login-email').focus()},50)}
function enter(session){
  $('view-login').hidden=true;$('view-setpass').hidden=true;$('app').hidden=false;
  var em=(session&&session.user&&session.user.email)||'';myEmail=em;$('who').textContent=em;$('s-email').textContent=em||'—';
  route();loadRequests();loadForms();loadRole();
}
$('form-login').addEventListener('submit',function(ev){
  ev.preventDefault();
  var email=$('login-email').value.trim(),pass=$('login-pass').value;
  if(!email||!pass){setMsg('login-msg','أدخل البريد وكلمة المرور.');return}
  var b=$('btn-login');b.disabled=true;b.textContent='جارٍ الدخول…';setMsg('login-msg','');
  sb.auth.signInWithPassword({email:email,password:pass}).then(function(r){
    b.disabled=false;b.textContent='دخول';
    if(r.error){setMsg('login-msg','بيانات الدخول غير صحيحة.');return}
    $('login-pass').value='';if(!location.hash)location.hash='#/overview';enter(r.data&&r.data.session);
  }).catch(function(){b.disabled=false;b.textContent='دخول';setMsg('login-msg','تعذر الاتصال. حاول مرة أخرى.')});
});

var pendingSession=null;
function showSetPass(session){
  pendingSession=session;
  $('app').hidden=true;$('view-login').hidden=true;$('view-setpass').hidden=false;
  document.title='تعيين كلمة المرور | دليل المحلة الكبرى';
  setTimeout(function(){$('setpass-pass').focus()},50);
}
$('form-setpass').addEventListener('submit',function(ev){
  ev.preventDefault();
  var p1=$('setpass-pass').value,p2=$('setpass-pass2').value;
  if(p1.length<8){setMsg('setpass-msg','كلمة المرور يجب ألا تقل عن 8 أحرف.');return}
  if(p1!==p2){setMsg('setpass-msg','كلمتا المرور غير متطابقتين.');return}
  var b=$('btn-setpass');b.disabled=true;b.textContent='جارٍ الحفظ…';setMsg('setpass-msg','');
  sb.auth.updateUser({password:p1}).then(function(r){
    b.disabled=false;b.textContent='حفظ والدخول إلى اللوحة';
    if(r.error){setMsg('setpass-msg','تعذر حفظ كلمة المرور. قد يكون رابط الدعوة منتهياً؛ اطلب دعوة جديدة.');return}
    $('setpass-pass').value='';$('setpass-pass2').value='';
    AUTH_LANDING=null;location.hash='#/overview';
    sb.auth.getSession().then(function(s2){enter((s2.data&&s2.data.session)||pendingSession);toast('تم تعيين كلمة المرور، أهلاً بك')});
  }).catch(function(){b.disabled=false;b.textContent='حفظ والدخول إلى اللوحة';setMsg('setpass-msg','تعذر الاتصال. حاول مرة أخرى.')});
});
$('btn-logout').addEventListener('click',function(){guard().then(function(ok){if(ok&&sb)sb.auth.signOut()})});

/* unsaved guard */
function dirty(){return view==='detail'&&current&&($('d-status').value!==(current.status||'')||$('d-note').value.trim()!==(current.reviewer_note||''))}
function guard(){if(!dirty())return Promise.resolve(true);return confirmBox('تغييرات غير محفوظة','لديك تعديلات لم تُحفظ على هذا الطلب. هل تريد تجاهلها؟','تجاهل التعديلات')}
window.addEventListener('beforeunload',function(e){if(dirty()){e.preventDefault();e.returnValue=''}});

/* routing */
var lastHash='';
function go(h){location.hash=h}
window.addEventListener('hashchange',function(){
  if(location.hash.indexOf('access_token=')>=0)return;
  if(location.hash===lastHash)return;
  var nh=location.hash;
  if(dirty()){location.hash=lastHash;guard().then(function(ok){if(ok){current=null;location.hash=nh}});return}
  route();
});
function route(){
  var h=location.hash.replace(/^#\/?/,'').split('/'),v=h[0]||'overview';
  lastHash=location.hash;
  var names={overview:'الرئيسية',requests:'طلبات الإضافة',businesses:'الأنشطة المنشورة',control:'التحكم والنشر',import:'استيراد الأنشطة',users:'المستخدمون والصلاحيات',categories:'القطاعات',locations:'المدن والقرى',notifications:'الإشعارات والمراقبة',settings:'الإعدادات والمساعدة',blog:'المقالات'};
  if(!names[v])v='overview';
  var crumbs=[['الرئيسية','#/overview']];
  if(v==='requests'&&h[1]){var r=findReq(decodeURIComponent(h[1]));
    if(!r&&!loaded){view='detail';if(businessExport)businessExport.route(false);showView('detail');$('d-title').textContent='جارٍ التحميل…';return}
    if(r){crumbs.push(['طلبات الإضافة','#/requests']);crumbs.push([r.request_no,null]);openDetail(r);setCrumbs(crumbs);return}
    toast('الطلب غير موجود','bad');go('#/requests');return}
  if(v!=='overview')crumbs.push([names[v],null]);
  setCrumbs(crumbs);view=v;showView(v);
  document.title=names[v]+' | دليل المحلة الكبرى';
  if(businessExport)businessExport.route(v==='businesses');
  if(v==='overview')renderOverview();if(v==='requests')renderRows();
  if(v==='users'){if(!isOwner()){go('#/overview');return}renderUsers()} if(v==='import'){if(!canEdit()){go('#/overview');return}renderImport()} if(v==='control')renderControl();if(v==='blog')renderBlog();if(v==='notifications')renderNotif();if(v==='businesses')ensureDir(function(){loadOverrides(renderBiz)});if(v==='categories')ensureDir(renderCats);if(v==='locations')ensureDir(renderLocs);
  closeMenu();$('main').focus({preventScroll:true});window.scrollTo(0,0);
}
function setCrumbs(c){var n=$('crumbs');n.innerHTML='';c.forEach(function(x,i){
  var last=i===c.length-1;
  if(x[1]&&!last){var a=el('a',null,x[0]);a.href=x[1];n.appendChild(a)}else{var s=el('span',last?'cur':null,x[0]);if(last)s.setAttribute('aria-current','page');n.appendChild(s)}
  if(!last)n.appendChild(el('span','sep','›'))})}
function showView(v){['overview','requests','detail','businesses','control','import','users','categories','locations','notifications','settings','blog'].forEach(function(x){$('view-'+x).hidden=(x!==v)});
  var navk=v==='detail'?'requests':v;
  [].forEach.call(document.querySelectorAll('[data-nav]'),function(a){if(a.getAttribute('data-nav')===navk)a.setAttribute('aria-current','page');else a.removeAttribute('aria-current')});}
function findReq(no){return rows.filter(function(r){return r.request_no===no})[0]}

/* mobile menu */
function closeMenu(){$('side').classList.remove('open');$('scrim').hidden=true;$('btn-menu').setAttribute('aria-expanded','false')}
$('btn-menu').addEventListener('click',function(){var o=!$('side').classList.contains('open');$('side').classList.toggle('open',o);$('scrim').hidden=!o;this.setAttribute('aria-expanded',o);if(o)$('nav').querySelector('a').focus()});
$('scrim').addEventListener('click',closeMenu);
document.addEventListener('keydown',function(e){
  if(e.key==='Escape')closeMenu();
  if(e.key==='/'&&!/INPUT|TEXTAREA|SELECT/.test((document.activeElement||{}).tagName||'')&&!$('dlg').open){
    var s={requests:'r-search',businesses:'b-search',locations:'l-search'}[view];if(s){e.preventDefault();$(s).focus()}}
});
[].forEach.call(document.querySelectorAll('[data-refresh]'),function(b){b.addEventListener('click',function(){loadRequests(true)})});

/* requests data */
function loadRequests(manual){
  setMsg('list-msg','');setMsg('ov-msg','');$('r-skel').hidden=false;
  sb.from('requests').select('id,request_no,business_name,status,source,payload,reviewer_note,created_at,reviewed_at')
    .order('created_at',{ascending:false}).limit(1000)
    .then(function(r){
      $('r-skel').hidden=true;
      if(r.error){loaded=true;var m='تعذر تحميل الطلبات. قد تكون الجلسة انتهت؛ سجّل الخروج ثم ادخل من جديد.';setMsg('list-msg',m);setMsg('ov-msg',m);renderOverview();return}
      rows=r.data||[];loaded=true;R.sel={};
      var n=rows.filter(function(x){return sidx(x.status)===0}).length;
      var nc=$('nav-count');nc.hidden=!n;nc.textContent=num(n);
      if(manual)toast('تم تحديث الطلبات');
      if(location.hash.indexOf('#/requests/')===0&&(view!=='detail'||!current||$('d-title').textContent==='جارٍ التحميل…'))route();else{renderChips();if(view==='requests')renderRows();if(view==='overview')renderOverview()}
    }).catch(function(){$('r-skel').hidden=true;loaded=true;setMsg('list-msg','تعذر الاتصال بقاعدة البيانات.');setMsg('ov-msg','تعذر الاتصال بقاعدة البيانات.')});
}
function cnt(i){return i<0?rows.length:rows.filter(function(r){return sidx(r.status)===i}).length}

/* overview */
function stat(label,val,sub,href,cls){var a=el(href?'a':'div','kpi'+(cls?' '+cls:''));if(href)a.href=href;
  a.innerHTML='<span class="kpi-n">'+esc(val)+'</span><span class="kpi-l">'+esc(label)+'</span>'+(sub?'<span class="kpi-s">'+esc(sub)+'</span>':'');return a}
function renderOverview(){
  var q=$('ov-req');q.innerHTML='';
  if(!loaded){q.innerHTML='<div class="skel"><i></i><i></i></div>'}
  else{
    q.appendChild(stat('إجمالي الطلبات',num(rows.length),null,'#/requests'));
    q.appendChild(stat('جديدة',num(cnt(0)),'تنتظر أول مراجعة','#/requests','hot'));
    q.appendChild(stat('قيد المراجعة أو تحتاج استكمال',num(cnt(1)+cnt(2))));
    q.appendChild(stat('معتمدة أو منشورة',num(cnt(4)+cnt(5))));
    q.appendChild(stat('مرفوضة',num(cnt(3))));
  }
  var L=$('ov-latest');L.innerHTML='';
  var open=rows.filter(function(r){return OPEN.indexOf(sidx(r.status))>=0}).slice(0,6);
  if(!open.length)L.innerHTML='<p class="empty-s">'+(loaded?'لا توجد طلبات تنتظر المراجعة.':'جارٍ التحميل…')+'</p>';
  open.forEach(function(r){var a=el('a','li');a.href='#/requests/'+encodeURIComponent(r.request_no);
    a.innerHTML='<span class="li-t">'+esc(r.business_name||'—')+'</span><span class="li-m">'+chip(sidx(r.status))+'<span class="mute small">'+esc(fdate(r.created_at))+'</span></span>';L.appendChild(a)});
  var A=$('ov-activity');A.innerHTML='';
  var act=rows.filter(function(r){return r.reviewed_at}).sort(function(a,b){return new Date(b.reviewed_at)-new Date(a.reviewed_at)}).slice(0,6);
  if(!act.length)A.innerHTML='<p class="empty-s">'+(loaded?'لم تتم أي مراجعة بعد.':'جارٍ التحميل…')+'</p>';
  act.forEach(function(r){var a=el('a','li');a.href='#/requests/'+encodeURIComponent(r.request_no);
    a.innerHTML='<span class="li-t">'+esc(r.business_name||'—')+'</span><span class="li-m">'+chip(sidx(r.status))+'<span class="mute small">'+esc(fdate(r.reviewed_at))+'</span></span>';A.appendChild(a)});
  ensureDir(renderDirStats);
}
function renderDirStats(){
  var d=$('ov-dir');d.innerHTML='';
  if(!dirOK){d.innerHTML='<p class="msg bad">تعذر تحميل بيانات الدليل العامة.</p>';return}
  d.appendChild(stat('نشاط في الدليل',num(dir.recs.length),null,'#/businesses'));
  d.appendChild(stat('موثّق ومنشور',num(dir.recs.filter(function(r){return r.verification_status==='PUBLISHED'}).length),'الباقي غير مؤكد من مصادر مفتوحة'));
  d.appendChild(stat('قطاع',num(dir.cats.length),null,'#/categories'));
  d.appendChild(stat('قرية',num(dir.villages.length),null,'#/locations'));
  d.appendChild(stat('وحدة محلية',num(dir.units.length),null,'#/locations'));
  var b=$('ov-bars');b.innerHTML='';var max=Math.max.apply(null,dir.cats.map(function(c){return c.n}))||1;
  dir.cats.slice().sort(function(a,c){return c.n-a.n}).forEach(function(c){
    var r=el('a','bar');r.href='#/businesses';r.addEventListener('click',function(){B.cat=c.slug});
    r.innerHTML='<span class="bar-l">'+esc(c.name_ar)+'</span><span class="bar-t"><i style="width:'+Math.max(2,Math.round(c.n/max*100))+'%"></i></span><span class="bar-n">'+num(c.n)+'</span>';b.appendChild(r)});
}

/* requests list */
function renderChips(){
  var c=$('chips');c.innerHTML='';
  ['الكل'].concat(STATUSES).forEach(function(n,i){var idx=i-1;
    var b=el('button','btn sm chipb');b.type='button';b.textContent=n+' ('+num(cnt(idx))+')';b.setAttribute('aria-pressed',R.filter===idx?'true':'false');
    b.addEventListener('click',function(){R.filter=idx;R.page=1;R.sel={};renderChips();renderRows()});c.appendChild(b)});
  var bs=$('bulk-status');bs.innerHTML='';allowedStatuses().forEach(function(s){var o=el('option',null,s);o.value=s;bs.appendChild(o)});
}
function filtered(){
  var q=norm(R.q);
  var l=rows.filter(function(r){
    if(R.filter>=0&&sidx(r.status)!==R.filter)return false;
    if(q&&!(norm(r.request_no).indexOf(q)>=0||norm(r.business_name).indexOf(q)>=0||norm(pay(r,'الهاتف')).indexOf(q)>=0))return false;
    return true});
  var s=R.sort;
  l.sort(function(a,b){
    if(s==='old')return new Date(a.created_at)-new Date(b.created_at);
    if(s==='name')return String(a.business_name||'').localeCompare(String(b.business_name||''),'ar');
    if(s==='status')return sidx(a.status)-sidx(b.status)||new Date(b.created_at)-new Date(a.created_at);
    return new Date(b.created_at)-new Date(a.created_at)});
  return l;
}
function renderRows(){
  renderChips();
  var list=filtered(),pages=Math.max(1,Math.ceil(list.length/PER));if(R.page>pages)R.page=pages;
  var tb=$('rows');tb.innerHTML='';
  var page=list.slice((R.page-1)*PER,R.page*PER);
  var em=$('r-empty');em.hidden=page.length>0;
  if(!page.length){em.innerHTML=!rows.length&&loaded?'<strong>لا توجد طلبات بعد</strong><p>عند إرسال أي طلب من صفحة «أضف نشاطك» سيظهر هنا.</p>':(loaded?'<strong>لا توجد طلبات مطابقة</strong><p>غيّر البحث أو الحالة المحددة.</p>':'جارٍ التحميل…')}
  page.forEach(function(r){
    var si=sidx(r.status),tr=el('tr',R.sel[r.id]?'sel':'');
    tr.innerHTML='<td class="chk" data-label=""><input type="checkbox" aria-label="تحديد الطلب '+esc(r.request_no)+'"'+(R.sel[r.id]?' checked':'')+'></td>'+
      '<td class="ltr" data-label="رقم الطلب"><a href="#/requests/'+encodeURIComponent(r.request_no)+'">'+esc(r.request_no)+'</a></td>'+
      '<td data-label="اسم النشاط" class="nm">'+esc(r.business_name||'—')+'</td>'+
      '<td data-label="القطاع">'+esc(catName(sectorOf(r)))+'</td>'+
      '<td data-label="الحالة">'+chip(si)+'</td>'+
      '<td data-label="تاريخ الإرسال">'+esc(fdate(r.created_at))+'</td>'+
      '<td data-label="آخر مراجعة">'+esc(fdate(r.reviewed_at))+'</td>';
    tr.querySelector('input').addEventListener('change',function(){if(this.checked)R.sel[r.id]=1;else delete R.sel[r.id];tr.classList.toggle('sel',this.checked);bulkUI()});
    tr.addEventListener('click',function(e){if(e.target.closest('a,input'))return;go('#/requests/'+encodeURIComponent(r.request_no))});
    tb.appendChild(tr)});
  pager('r-pager',list.length,R.page,PER,function(p){R.page=p;renderRows()});
  var all=$('r-all');all.checked=page.length>0&&page.every(function(r){return R.sel[r.id]});all.onchange=function(){page.forEach(function(r){if(all.checked)R.sel[r.id]=1;else delete R.sel[r.id]});renderRows()};
  bulkUI();
}
function bulkUI(){var n=Object.keys(R.sel).length;$('bulk').hidden=!n||!canReview();$('bulk-n').textContent='المحدد: '+num(n);var d=$('bulk-delete');if(d)d.hidden=!canEdit()}
$('bulk-clear').addEventListener('click',function(){R.sel={};renderRows()});
$('bulk-apply').addEventListener('click',function(){
  var ids=Object.keys(R.sel),st=$('bulk-status').value;if(!ids.length)return;
  confirmBox('تغيير حالة '+num(ids.length)+' طلب','ستتغير الحالة إلى «'+st+'» ويُسجَّل وقت المراجعة. هل تتابع؟','تطبيق').then(function(ok){
    if(!ok)return;var b=$('bulk-apply');b.disabled=true;
    sb.from('requests').update({status:st,reviewed_at:new Date().toISOString()}).in('id',ids).select().then(function(r){
      b.disabled=false;
      if(r.error){toast('تعذر التحديث: '+(r.error.message||'خطأ'),'bad');return}
      var got=r.data||[];got.forEach(function(u){var i=rows.findIndex(function(x){return x.id===u.id});if(i>=0)rows[i]=Object.assign({},rows[i],u)});
      if(got.length!==ids.length)toast('تم تحديث '+num(got.length)+' من '+num(ids.length)+'، والباقي بلا صلاحية','bad');else toast('تم تحديث '+num(got.length)+' طلب');
      R.sel={};renderRows();
      if(st==='معتمد للنشر'&&got.length)triggerPublish().then(publishNotice);
    }).catch(function(){b.disabled=false;toast('تعذر الاتصال. حاول مرة أخرى.','bad')})});
});

var DELETABLE=['جديد','قيد المراجعة','يحتاج استكمال','مرفوض'];
$('bulk-delete').addEventListener('click',function(){
  if(!canEdit()){toast('الحذف المتعدد للمالك والمحرر فقط','bad');return}
  var sel=rows.filter(function(r){return R.sel[r.id]});
  var okRows=sel.filter(function(r){return DELETABLE.indexOf(r.status)>=0});
  var blocked=sel.filter(function(r){return DELETABLE.indexOf(r.status)<0});
  if(!okRows.length){toast('لا يمكن حذف المحدد: الطلبات «معتمد للنشر» و«تم النشر» محمية من الحذف. ألغِ تحديدها أو غيّر حالتها أولاً.','bad');return}
  var note=blocked.length?(' سيتم تخطي '+num(blocked.length)+' طلب محمي («معتمد للنشر»/«تم النشر»): '+blocked.map(function(r){return r.request_no+' ('+r.status+')'}).join('، ')+'.'):'';
  bulkDeletePending={okRows:okRows,blocked:blocked};
  $('bdd-body').textContent='سيتم حذف '+num(okRows.length)+' طلب غير منشور نهائياً (جديد/قيد المراجعة/يحتاج استكمال/مرفوض)، ويُسجَّل الحذف في سجل التدقيق.'+note;
  $('bdd-count').textContent=okRows.length;
  $('bdd-confirm').value='';setMsg('bdd-msg','');
  var d=$('bulk-delete-dlg');if(d.showModal)d.showModal();else d.setAttribute('open','');
  $('bdd-confirm').focus();
});
var bulkDeletePending=null;
function closeBulkDeleteDlg(){var d=$('bulk-delete-dlg');if(d.close)d.close();d.removeAttribute('open');bulkDeletePending=null}
$('bdd-cancel').addEventListener('click',closeBulkDeleteDlg);
$('bdd-form').addEventListener('submit',function(ev){
  ev.preventDefault();if(!bulkDeletePending)return;
  var okRows=bulkDeletePending.okRows,blocked=bulkDeletePending.blocked;
  var typed=$('bdd-confirm').value.trim().replace(/[٠-٩]/g,function(c){return '٠١٢٣٤٥٦٧٨٩'.indexOf(c)});
  if(typed!==String(okRows.length)){setMsg('bdd-msg','لم يتم الحذف: العدد المكتوب غير مطابق.');$('bdd-confirm').focus();return}
  closeBulkDeleteDlg();
  var b=$('bulk-delete');b.disabled=true;
  sb.rpc('delete_requests',{p_ids:okRows.map(function(r){return r.id})}).then(function(r){
    b.disabled=false;
    if(r.error){toast('تعذر الحذف: '+(r.error.message||'خطأ')+' — تأكد من تطبيق ترحيل قاعدة البيانات 012','bad');return}
    var deleted=(r.data&&r.data.deleted)||[],skipped=(r.data&&r.data.skipped)||[];
    var gone={};deleted.forEach(function(id){gone[id]=1});
    rows=rows.filter(function(x){return !gone[x.id]});R.sel={};
    toast('تم حذف '+num(deleted.length)+' طلب'+(skipped.length||blocked.length?'، وتخطي '+num(skipped.length+blocked.length)+' محمي':''));
    renderRows();
  }).catch(function(){b.disabled=false;toast('تعذر الاتصال. حاول مرة أخرى.','bad')});
});
$('r-search').addEventListener('input',debounce(function(){R.q=this.value.trim();R.page=1;renderRows()},120));
$('r-sort').addEventListener('change',function(){R.sort=this.value;R.page=1;renderRows()});
function debounce(f,ms){var t;return function(){var s=this,a=arguments;clearTimeout(t);t=setTimeout(function(){f.apply(s,a)},ms)}}
function pager(id,total,page,per,cb){
  var p=$(id);p.innerHTML='';if(total<=per){if(total)p.appendChild(el('span','mute small','النتائج: '+num(total)));return}
  var pages=Math.ceil(total/per);
  function b(t,pg,dis,lab){var x=el('button','btn sm',t);x.type='button';x.disabled=dis;if(lab)x.setAttribute('aria-label',lab);x.addEventListener('click',function(){cb(pg);window.scrollTo({top:0})});return x}
  p.appendChild(b('السابق',page-1,page<=1));
  p.appendChild(el('span','pg','صفحة '+num(page)+' من '+num(pages)+' ('+num(total)+' نتيجة)'));
  p.appendChild(b('التالي',page+1,page>=pages));
}


/* instant publish: after approval, ask the Edge Function to dispatch the
   publish-bridge workflow now. Failure never fails the approval itself:
   the 5-minute scheduled run is the safety net. No keys live in the browser;
   the function verifies the admin JWT server-side. */
var lastControlError='';
function invokeControl(body){
  lastControlError='';
  if(!sb||!sb.functions||!sb.functions.invoke){lastControlError='no_client';return Promise.resolve(null)}
  /* Pass the session token explicitly: functions.invoke normally does,
     but a stale/restored session could send only the anon key, which the
     function (correctly) rejects as unauthorized. */
  return sb.auth.getSession().then(function(sr){
    var tok=sr&&sr.data&&sr.data.session&&sr.data.session.access_token;
    if(!tok){lastControlError='no_session';return null}
    return sb.functions.invoke('publish-trigger',{body:body,headers:{Authorization:'Bearer '+tok}});
  }).then(function(r){
    if(!r)return null;
    if(r.error){
      var ctx=r.error.context||{};
      lastControlError=(ctx.status?('HTTP '+ctx.status+' '):'')+((r.data&&r.data.error)||r.error.message||'error');
      /* supabase-js puts the JSON body on error.context for non-2xx;
         surface its machine code when readable. */
      if(ctx&&typeof ctx.json==='function')return ctx.json().then(function(j){
        if(j&&j.error)lastControlError=(ctx.status?('HTTP '+ctx.status+' '):'')+j.error;
        return null}).catch(function(){return null});
      return null;
    }
    var d=r.data;
    if(typeof d==='string'){try{d=JSON.parse(d)}catch(e){}}
    if(d&&d.ok===undefined&&d.dispatched!==undefined)d.ok=true;
    return d||{ok:true};
  }).catch(function(e){lastControlError=(e&&e.message)||'network';return null});
}
function controlErrorNote(){return lastControlError?(' (السبب: '+lastControlError+')'):''}
function triggerPublish(src){
  return invokeControl({action:'publish',source:src||'admin-approval'})
    .then(function(d){return !!(d&&d.ok&&d.dispatched!==false)});
}

/* control panel: choosing executes immediately */
var ctlPoll=null,ctlBusy=false;
function runState(run){
  if(!run)return '<span class="run-state">لا تشغيل بعد</span>';
  var st=run.status==='completed'
    ?(run.conclusion==='success'?'<span class="run-state ok">نجح ✓</span>':'<span class="run-state bad">فشل ✗</span>')
    :'<span class="run-state run">جارٍ التنفيذ…</span>';
  var link=run.html_url?' · <a href="'+esc(run.html_url)+'" target="_blank" rel="noopener">تفاصيل التشغيل</a>':'';
  return st+'<div class="mute small">آخر تشغيل: '+esc(fdate(run.created_at))+(run.event==='schedule'?' (مجدول)':'')+link+'</div>';
}
function renderControlStatus(d){
  $('ctl-publish-status').innerHTML=runState(d&&d.publish);
  $('ctl-daily-status').innerHTML=runState(d&&d.daily);
  var ts=$('ctl-trusted-status');if(ts)ts.innerHTML=runState(d&&d.trusted);
}
function loadControlStatus(){
  return invokeControl({action:'status'}).then(function(d){
    if(d&&d.ok){renderControlStatus(d);return d}
    setMsg('ctl-msg','تعذر جلب حالة التشغيل'+controlErrorNote()+' — قد تحتاج دالة التحكم إلى إعادة نشر بعد التحديث.');
    return null;
  });
}
function pollControl(){
  if(ctlPoll)clearInterval(ctlPoll);
  var tries=0;
  ctlPoll=setInterval(function(){
    tries++;
    loadControlStatus().then(function(d){
      var running=d&&[d.publish,d.daily,d.trusted].some(function(r){return r&&r.status!=='completed'});
      if(!running||tries>=20){clearInterval(ctlPoll);ctlPoll=null;
        if(d&&tries<20)setMsg('ctl-msg','اكتمل التنفيذ — راجع الحالة أعلاه، والمقترحات الجديدة في «طلبات الإضافة».',true);}
    });
  },15000);
}
function controlAction(action,label){
  if(ctlBusy)return;ctlBusy=true;
  var btns=document.querySelectorAll('.ctl-btn');
  [].forEach.call(btns,function(b){b.disabled=true});
  setMsg('ctl-msg','بدأ التنفيذ: '+label+'…',true);
  invokeControl({action:action,source:'admin-control'}).then(function(d){
    ctlBusy=false;[].forEach.call(btns,function(b){b.disabled=false});
    if(d&&d.ok&&d.dispatched){
      toast('بدأ التنفيذ: '+label);
      setMsg('ctl-msg','بدأ التنفيذ: '+label+' — الحالة تتحدث تلقائياً هنا.',true);
      setTimeout(loadControlStatus,4000);pollControl();
    }else{
      setMsg('ctl-msg','تعذر بدء التنفيذ'+controlErrorNote()+'. الجدولة التلقائية ما زالت تعمل (النشر كل 5 دقائق، والتحديث اليومي صباحاً).');
      toast('تعذر بدء التنفيذ','bad');
    }
  });
}
function renderControl(){loadControlStatus()}
$('ctl-publish').addEventListener('click',function(){controlAction('publish','نشر الآن')});
$('ctl-daily').addEventListener('click',function(){controlAction('daily_update','التحديث اليومي')});
$('ctl-daily-dry').addEventListener('click',function(){controlAction('daily_dry_run','تجربة التحديث اليومي بدون إدخال')});
var co=$('ctl-overture');if(co)co.addEventListener('click',function(){controlAction('overture_update','فحص Overture')});
var cod=$('ctl-overture-dry');if(cod)cod.addEventListener('click',function(){controlAction('overture_dry_run','تجربة Overture بدون إدخال')});
var cw=$('ctl-wikidata');if(cw)cw.addEventListener('click',function(){controlAction('wikidata_update','فحص Wikidata')});
$('ctl-refresh').addEventListener('click',function(){loadControlStatus().then(function(d){if(d)toast('تم تحديث الحالة')})});
function publishNotice(started){
  if(started)toast('تم الاعتماد وبدأ النشر فوراً — سيظهر النشاط بعد البناء والفحص الحي (دقائق)');
  else toast('تم الاعتماد — تعذر الإطلاق الفوري، وسيُنشر في التشغيل المجدول خلال 5 دقائق','bad');
}

/* request detail */
function openDetail(r){
  current=r;view='detail';if(businessExport)businessExport.route(false);showView('detail');
  document.title='طلب '+r.request_no+' | دليل المحلة الكبرى';
  $('d-title').textContent=r.business_name||('طلب '+r.request_no);
  $('d-chip').innerHTML=chip(sidx(r.status));
  var dl=$('d-fields');dl.innerHTML='';
  function add(k,v,ltr){if(v==null||v==='')return;
    var dt=el('dt',null,k),dd=el('dd',ltr?'ltr':null);
    if(/^https?:\/\//.test(v)){var a=el('a',null,v);a.href=v;a.target='_blank';a.rel='noopener noreferrer';dd.appendChild(a)}
    else if(/^\+?[\d\s\-()]{7,}$/.test(v)){var t=el('a',null,v);t.href='tel:'+v.replace(/[^\d+]/g,'');dd.appendChild(t)}
    else dd.textContent=v;
    dl.appendChild(dt);dl.appendChild(dd);}
  add('رقم الطلب',r.request_no,true);add('تاريخ الإرسال',fdate(r.created_at));add('آخر مراجعة',fdate(r.reviewed_at));add('المصدر',r.source,true);
  var p=r.payload||{};
  var EN=[['اسم النشاط',['name_ar','name']],['القطاع',['category_slug','category','category_label']],['التخصص',['specialty','subcategory']],['المنطقة',['area_id','area','village_id']],['العنوان بالتفصيل',['address_text','address']],['وصف مختصر للنشاط',['desc','description']],['رقم هاتف النشاط',['phone_number','business_phone','contact_phone','telephone','mobile','tel','phone']],['موافقة نشر رقم الهاتف',['consent_publish_phone','publish_phone','phone_consent','publish_phone_consent','consent_to_publish_phone','show_phone','phone_visible','display_phone','consent']],['الموقع الإلكتروني',['website_url','website']],['صفحة فيسبوك',['facebook_url','facebook']],['مواعيد العمل',['hours','working_hours']],['مصدر البيانات',['source','data_source']]];
  EN.forEach(function(pair){if(p[pair[0]]!=null&&p[pair[0]]!=='')return;
    for(var i=0;i<pair[1].length;i++){var v=p[pair[1][i]];if(v!=null&&v!==''){
      add(pair[0],pair[0]==='القطاع'?catName(v):v,/^https?:\/\//.test(v)||/^[+\d][\d\s\-()]+$/.test(v));break}}});
  Object.keys(p).forEach(function(k){
    if(SKIP_KEYS.indexOf(k)>=0)return;var v=p[k];if(v==null||v==='')return;
    var ltr=/^\+?[\d\s\-()]+$/.test(v)||/^https?:\/\//.test(v)||/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(v);
    add(k,k==='القطاع'?catName(v):vlabel(k,v),ltr);});
  var sel=$('d-status');sel.innerHTML='';
  var opts=allowedStatuses().slice();if(opts.indexOf(r.status)<0)opts.push(r.status);
  opts.forEach(function(s){var o=el('option',null,s);o.value=s;if(s===r.status)o.selected=true;
    if(!canEdit()&&(s==='معتمد للنشر'||s==='تم النشر'))o.disabled=true;sel.appendChild(o)});
  sel.disabled=!canReview();$('d-note').disabled=!canReview();
  $('d-note').value=r.reviewer_note||'';
  $('d-count').textContent=num($('d-note').value.length);
  setMsg('d-msg','');syncDirty();
  var list=filtered(),i=list.findIndex(function(x){return x.id===r.id});
  $('btn-prev').disabled=i<=0;$('btn-next').disabled=i<0||i>=list.length-1;
  $('btn-prev').onclick=function(){if(i>0)go('#/requests/'+encodeURIComponent(list[i-1].request_no))};
  $('btn-next').onclick=function(){if(i<list.length-1)go('#/requests/'+encodeURIComponent(list[i+1].request_no))};
  window.scrollTo(0,0);$('main').focus({preventScroll:true});
}
function syncDirty(){var d=dirty();$('btn-save').disabled=!d;$('btn-reset').disabled=!d}
$('d-status').addEventListener('change',function(){setMsg('d-msg','');syncDirty()});
$('d-note').addEventListener('input',function(){$('d-count').textContent=num(this.value.length);setMsg('d-msg','');syncDirty()});
$('btn-reset').addEventListener('click',function(){if(current)openDetail(current)});
$('btn-back').addEventListener('click',function(){go('#/requests')});
$('d-form').addEventListener('submit',function(ev){ev.preventDefault();save()});
function save(){
  if(!current||!dirty())return;
  var st=$('d-status').value,changed=st!==current.status;
  var pre=(changed&&CONFIRM_STATUS.indexOf(st)>=0)?confirmBox('تأكيد تغيير الحالة','سيتم تغيير حالة الطلب إلى «'+st+'». هل تتابع؟','تأكيد وحفظ'):Promise.resolve(true);
  pre.then(function(ok){if(!ok)return;
    var b=$('btn-save');b.disabled=true;b.textContent='جارٍ الحفظ…';setMsg('d-msg','');
    sb.from('requests').update({status:st,reviewer_note:$('d-note').value.trim()||null,reviewed_at:new Date().toISOString()}).eq('id',current.id).select()
    .then(function(r){
      b.textContent='حفظ';
      if(r.error){b.disabled=false;setMsg('d-msg','تعذر الحفظ: '+(r.error.message||'خطأ غير معروف'));toast('تعذر الحفظ','bad');return}
      if(!r.data||r.data.length===0){b.disabled=false;setMsg('d-msg','لم يُحفظ التغيير: لا يملك هذا الحساب صلاحية المراجعة.');toast('لم يُحفظ التغيير','bad');return}
      var u=r.data[0],i=rows.findIndex(function(x){return x.id===u.id});
      if(i>=0)rows[i]=Object.assign({},rows[i],u);current=rows[i]||current;
      openDetail(current);setMsg('d-msg','تم الحفظ.',true);
      if(st==='معتمد للنشر'){setMsg('d-msg','تم الاعتماد، جارٍ بدء النشر فوراً…',true);triggerPublish().then(function(started){publishNotice(started);setMsg('d-msg',started?'بدأ النشر فوراً — سيظهر النشاط بعد البناء والفحص الحي (دقائق).':'تم الاعتماد — سيُنشر في التشغيل المجدول خلال 5 دقائق.',true)});}
      else toast('تم حفظ المراجعة');
    }).catch(function(){b.disabled=false;b.textContent='حفظ';setMsg('d-msg','تعذر الاتصال. حاول مرة أخرى.');toast('تعذر الاتصال','bad')})});
}

/* public directory (read-only static data) */
function ensureDir(cb){
  if(dirOK){cb();return}
  if(!dirP){
    ['b-skel'].forEach(function(i){$(i).hidden=false});
    var g=function(u){return fetch(u).then(function(r){if(!r.ok)throw new Error(u);return r.json()})};
    var adminVillages=sb?sb.from('admin_villages').select('*').order('id')
      .then(function(x){return x.error?[]:(x.data||[])}).catch(function(){return[]}):Promise.resolve([]);
    dirP=Promise.all([g('../data/businesses/records.json'),g('../data/categories/categories.json'),g('../data/geography/villages.json'),g('../data/geography/local-units.json'),g('../data/geography/neighborhoods.json'),adminVillages]).then(function(a){
      var recs=a[0].records,cats=a[1].records,villages=a[2].records,units=a[3].records,nb=a[4].records;
      window.__adminVillages=a[5]||[];
      var known={};villages.forEach(function(v){known[v.id]=1});
      (a[5]||[]).forEach(function(r){if(r.is_active&&!known[r.id])villages.push({
        id:r.id,name_ar:r.name_ar,type:r.type==='hamlet'?'hamlet_izba':'village',
        local_unit:r.local_unit_name,verification_status:'reported_secondary',
        source_admin:true,coordinates:(r.lat!=null&&r.lon!=null)?{lat:r.lat,lon:r.lon}:null})});
      var byV={},byU={},byN={},cs={};villages.forEach(function(v){byV[v.id]=v});units.forEach(function(u){byU[u.id]=u});nb.forEach(function(n){byN[n.id]=n});
      cats.forEach(function(c){cs[c.slug]=c;c.n=0});
      recs.forEach(function(r){if(cs[r.category_slug])cs[r.category_slug].n++;
        var l=r.location||{};r._area=l.village_id&&byV[l.village_id]?byV[l.village_id].name_ar:(l.district_id&&byN[l.district_id]?byN[l.district_id].name_ar:'مدينة المحلة الكبرى');
        r._vid=l.village_id||'';r._n=norm(r.name_ar+' '+(r.name_en||'')+' '+((r.contact||{}).phone||''))});
      villages.forEach(function(v){v.n=recs.filter(function(r){return r._vid===v.id}).length});
      dir={recs:recs,cats:cats,catBySlug:cs,villages:villages,units:units,byU:byU};dirOK=true;
    }).catch(function(){dirOK=false;dirP=null});
  }
  dirP.then(function(){['b-skel'].forEach(function(i){$(i).hidden=true});if(!dirOK)toast('تعذر تحميل بيانات الدليل العامة','bad');cb()});
}

/* businesses (admin edit/delete/activate via overrides layer) */
function fillSelect(id,opts,val){var s=$(id);if(s.options.length)return;opts.forEach(function(o){var e=el('option',null,o[1]);e.value=o[0];s.appendChild(e)});s.value=val||''}
function bizHasPhone(r){if(((r.contact||{}).phone||'').trim())return true;var ov=OV[r.id];return !!(ov&&ov.action==='edit'&&ov.fields&&ov.fields.contact&&(ov.fields.contact.phone||'').trim())}
/* An admin edit wins over the published record field by field, including
   clearing a value: a saved facebook:null means «بدون فيسبوك» even when the
   original record still carries a page. */
function bizField(r,section,key){var ov=OV[r.id],f=(ov&&ov.action==='edit'&&ov.fields&&ov.fields[section])||null;
  if(f&&Object.prototype.hasOwnProperty.call(f,key))return f[key];
  return (r[section]||{})[key]}
function bizHasFacebook(r){return !!String(bizField(r,'contact','facebook')||'').trim()}
function bizImageUrl(r){var ov=OV[r.id],f=(ov&&ov.action==='edit'&&ov.fields)||{};
  var u=Object.prototype.hasOwnProperty.call(f,'image_url')?f.image_url:r.image_url;
  return (u&&/^https:\/\//.test(u))?u:''}
function bizUploadImage(file,id){var path=(id||'activity')+'-'+Date.now().toString(36)+'-'+Math.random().toString(36).slice(2,8)+'.'+BLOG_IMAGE_TYPES[file.type];
 return sb.storage.from('business-images').upload(path,file,{contentType:file.type,cacheControl:'31536000',upsert:false}).then(function(r){
  if(r.error)throw new Error('تعذر رفع الصورة: '+r.error.message+' — تأكد أن هجرة 024 مطبقة.');
  return sb.storage.from('business-images').getPublicUrl(path).data.publicUrl})}
function bizDeleteStoredImage(url){var m=String(url||'').match(/\/storage\/v1\/object\/public\/business-images\/(.+)$/);
 if(m&&sb)sb.storage.from('business-images').remove([decodeURIComponent(m[1])]).catch(function(){})}
function bizImagePreview(url){var box=$('be-image-preview'),img=$('be-image-img'),rm=$('be-image-remove');if(!box||!img)return;
 if(url){img.src=url;box.hidden=false;if(rm)rm.checked=false}else{img.removeAttribute('src');box.hidden=true;if(rm)rm.checked=false}}
function bizHasCoords(r){var c=bizField(r,'location','coordinates');
  if(!c||c.lat==null||c.lon==null||c.lat===''||c.lon==='')return false;
  var lat=Number(c.lat),lon=Number(c.lon);
  return isFinite(lat)&&isFinite(lon)&&lat>=-90&&lat<=90&&lon>=-180&&lon<=180&&!(lat===0&&lon===0)}
function bizAll(){return dir.recs.concat(inactiveRecs())}
/* Single source of truth for the businesses list AND filtered export:
   every filter (search/sector/area/verification/status/phone/coords/
   facebook) applies identically, inactive rows included. */
function bizFiltered(all){
  var q=norm(B.q);
  var l=all.filter(function(r){
    if(B.cat&&r.category_slug!==B.cat)return false;if(B.area&&r._area!==B.area)return false;if(B.ver&&r.verification_status!==B.ver)return false;
    if(B.act==='active'&&isInactive(r))return false;if(B.act==='inactive'&&!isInactive(r))return false;
    if(B.phone==='has'&&!bizHasPhone(r))return false;if(B.phone==='none'&&bizHasPhone(r))return false;
    if(B.coords==='has'&&!bizHasCoords(r))return false;if(B.coords==='none'&&bizHasCoords(r))return false;
    if(B.facebook==='has'&&!bizHasFacebook(r))return false;if(B.facebook==='none'&&bizHasFacebook(r))return false;
    return !q||r._n.indexOf(q)>=0});
  l.sort(function(a,b){
    if(B.sort==='cat')return catName(a.category_slug).localeCompare(catName(b.category_slug),'ar')||a.name_ar.localeCompare(b.name_ar,'ar');
    if(B.sort==='area')return a._area.localeCompare(b._area,'ar')||a.name_ar.localeCompare(b.name_ar,'ar');
    return a.name_ar.localeCompare(b.name_ar,'ar')});
  return l;
}
function bizExportRecord(r){
  var ov=OV[r.id],f=(ov&&ov.action==='edit'&&ov.fields)||{};
  var out=JSON.parse(JSON.stringify(r));
  Object.keys(out).forEach(function(k){if(k.charAt(0)==='_')delete out[k]});
  ['name_ar','category_slug','specialty','description','working_hours','image_url'].forEach(function(k){
    if(Object.prototype.hasOwnProperty.call(f,k))out[k]=f[k]});
  if(f.contact)out.contact=Object.assign({},out.contact||{},f.contact);
  if(f.location)out.location=Object.assign({},out.location||{},f.location);
  out.area=r._area;out.admin_active=!isInactive(r);
  out.admin_override=ov?ov.action:null;
  return out;
}
function bizExportRecords(scope){
  if(!dirOK)return null;
  var all=bizAll();
  return (scope==='filtered'?bizFiltered(all):all).map(bizExportRecord);
}
function renderBiz(){
  if(!dirOK){$('b-rows').innerHTML='';$('b-empty').hidden=false;$('b-empty').innerHTML='<strong>تعذر تحميل بيانات الدليل</strong><p>حدّث الصفحة وحاول مرة أخرى.</p>';return}
  fillSelect('b-cat',[['','كل القطاعات']].concat(dir.cats.map(function(c){return [c.slug,c.name_ar]})),B.cat);
  var areas={};dir.recs.forEach(function(r){areas[r._area]=1});
  fillSelect('b-area',[['','كل المناطق']].concat(Object.keys(areas).sort(function(a,b){return a.localeCompare(b,'ar')}).map(function(a){return [a,a]})),B.area);
  $('b-cat').value=B.cat;
  var all=bizAll();
  var nHas=all.filter(bizHasPhone).length;
  $('b-phone').options[0].text='الكل ('+num(all.length)+')';
  $('b-phone').options[1].text='له هاتف ('+num(nHas)+')';
  $('b-phone').options[2].text='بدون هاتف ('+num(all.length-nHas)+')';
  var nCoords=all.filter(bizHasCoords).length;
  $('b-coords').options[0].text='الكل ('+num(all.length)+')';
  $('b-coords').options[1].text='له إحداثيات ('+num(nCoords)+')';
  $('b-coords').options[2].text='بدون إحداثيات ('+num(all.length-nCoords)+')';
  var nFb=all.filter(bizHasFacebook).length;
  $('b-facebook').options[0].text='الكل ('+num(all.length)+')';
  $('b-facebook').options[1].text='له فيسبوك ('+num(nFb)+')';
  $('b-facebook').options[2].text='بدون فيسبوك ('+num(all.length-nFb)+')';
  var l=bizFiltered(all);
  var pages=Math.max(1,Math.ceil(l.length/BPER));if(B.page>pages)B.page=pages;
  var tb=$('b-rows');tb.innerHTML='';
  l.slice((B.page-1)*BPER,B.page*BPER).forEach(function(r){var tr=el('tr');
    var ph=(r.contact||{}).phone||'',ov=OV[r.id],inact=isInactive(r);
    var phHidden=!ph&&ov&&ov.action==='edit'&&ov.fields&&ov.fields.contact&&ov.fields.contact.phone;
    var badge=ov?(ov.action==='delete'?'<span class="ov-badge del">محذوف — بانتظار النشر</span>':(inact?'<span class="ov-badge del">غير نشط</span>':'<span class="ov-badge">معدّل إدارياً</span>')):'';
    var ver=r.verification_status?(r.verification_status==='PUBLISHED'?'منشور ومؤكد':'غير مؤكد'):'—';
    /* Data source is admin-only (Yusuf, 2026-12-30): shown here, never on
       the public activity page. */
    var srcName=r.source_name||((r.sources&&r.sources[0]&&(r.sources[0].name||r.sources[0].title))||'');
    var imgUrl=bizImageUrl(r);tr.innerHTML='<td data-label="النشاط" class="nm">'+(imgUrl?'<img src="'+esc(imgUrl)+'" alt="" loading="lazy" style="width:72px;height:48px;object-fit:cover;border-radius:8px;display:block;margin-bottom:6px">':'')+esc(r.name_ar)+badge+(r.specialty?'<br><span class="mute small">'+esc(r.specialty)+'</span>':'')+(srcName?'<br><span class="mute small">المصدر: '+esc(srcName)+'</span>':'')+'</td><td data-label="القطاع">'+esc(catName(r.category_slug))+'</td><td data-label="المنطقة">'+esc(r._area)+'</td><td data-label="الهاتف" class="ltr">'+esc(ph||(phHidden?'مخفي عن الزوار':'—'))+'</td><td data-label="التحقق"><span class="vs '+(r.verification_status==='PUBLISHED'?'ok':'')+'">'+ver+'</span></td><td data-label="إجراءات"><span class="row-actions">'+(inact?'':'<a class="btn sm" target="_blank" rel="noopener" href="../business/'+encodeURIComponent(r.slug)+'/">الصفحة العامة<span class="sr"> لـ '+esc(r.name_ar)+'</span></a>')+'</span></td>';
    var act=tr.querySelector('.row-actions');
    function abtn(label,fn){var b=el('button','btn sm',label);b.type='button';b.disabled=ovError||!canEdit();if(!canEdit())b.title='التعديل والحذف والتفعيل للمالك والمحرر فقط — دورك الحالي: '+(ROLE_AR[myRole]||myRole);b.addEventListener('click',function(){fn(r)});act.appendChild(b);return b}
    /* Always render the edit/active/delete controls: hiding them when the
       role lookup returns viewer/reviewer left the owner staring at only
       «الصفحة العامة» with no clue why (2026-12-28 screenshot). Disabled
       + title explains, and the server still enforces the role. */
    abtn('تعديل',openBizEdit);
    if(inact)abtn('إعادة نشر',function(x){toggleBizActive(x,true)});
    else if(!ov||ov.action!=='delete')abtn('إخفاء (إلغاء النشر)',function(x){toggleBizActive(x,false)});
    if(ov)abtn('استرجاع الأصل',restoreBiz);else abtn('حذف',openBizDelete);
    tb.appendChild(tr)});
  renderDeleted();
  var em=$('b-empty');em.hidden=l.length>0;if(!l.length)em.innerHTML='<strong>لا توجد أنشطة مطابقة</strong><p>غيّر البحث أو الفلاتر.</p>';
  $('b-msg').textContent=num(l.length)+' من '+num(all.length)+' نشاط'+(canEdit()?'':' — دورك الحالي «'+(ROLE_AR[myRole]||myRole)+'»'+(myEmail?' ('+myEmail+')':'')+'، فأزرار التعديل والحذف والتفعيل معطّلة؛ سجّل الدخول بحساب المالك أو اطلب ترقية دورك من صفحة المستخدمين.');
  pager('b-pager',l.length,B.page,BPER,function(p){B.page=p;renderBiz()});
}

/* admin overrides: edit/delete published businesses. Decisions are stored
   in Supabase business_overrides (RLS: admin only) and applied by the
   publish bridge on every run; removing the row restores the original. */
function isInactive(r){var ov=OV[r.id];return !!(ov&&ov.action==='edit'&&ov.fields&&ov.fields.active===false)}
/* «إظهار رقم الهاتف للزوار» default: an explicit saved toggle wins;
   a legacy override that already carries a phone (added before the
   toggle existed) prefills ON so one save publishes it; otherwise the
   record's own consent decides (public-source phones stay shown). */
function phoneShowDefault(r,f,con){
  if(typeof f.phone_consent==='boolean')return f.phone_consent;
  if(con.phone)return true;
  if(r.phone_consent===false)return false;
  return !!((r.contact||{}).phone);
}
/* Inactive businesses are removed from public records.json, so rebuild
   their admin rows from the override fields saved at deactivation. */
function inactiveRecs(){
  var inDir={};dir.recs.forEach(function(r){inDir[r.id]=1});
  return Object.keys(OV).filter(function(id){return !inDir[id]&&OV[id].action==='edit'&&OV[id].fields&&OV[id].fields.active===false})
    .map(function(id){var f=OV[id].fields,loc=f.location||{},con=f.contact||{};
      var vil=loc.area_type==='village'?dir.villages.filter(function(v){return v.id===loc.village_id})[0]:null;
      return {id:id,slug:id,name_ar:f.name_ar||id,category_slug:f.category_slug||'',
        specialty:f.specialty||null,description:f.description||null,working_hours:f.working_hours||null,image_url:f.image_url||null,
        verification_status:null,_inactive:true,_vid:vil?vil.id:'',phone_consent:f.phone_consent,
        _area:vil?vil.name_ar:'مدينة المحلة الكبرى',
        _n:norm((f.name_ar||id)+' '+(con.phone||'')),
        contact:{phone:con.phone||null,website:con.website||null,facebook:con.facebook||null},
        location:{area_type:loc.area_type||'city',village_id:loc.village_id||null,address_text:loc.address_text||null,coordinates:loc.coordinates||null,google_maps_url:loc.google_maps_url||null}}});
}
/* Full current edit fields for a row (record + existing override), so
   toggling active never loses earlier edits. */
function currentBizFields(r){
  var ov=OV[r.id],f=(ov&&ov.action==='edit'&&ov.fields)||{},loc=f.location||{},con=f.contact||{};
  var area=loc.area_type==='village'?loc.village_id:(loc.area_type==='city'?'city-mahalla':(r._vid||'city-mahalla'));
  return {name_ar:f.name_ar||r.name_ar,category_slug:f.category_slug||r.category_slug,
    /* Preserve the phone-visibility decision across إيقاف/تفعيل without
       silently consenting: only an already-saved toggle, or a phone that
       is already public, stays ON. */
    phone_consent:typeof f.phone_consent==='boolean'?f.phone_consent
      :(r.phone_consent===false?false:!!((r.contact||{}).phone)),
    specialty:f.specialty!=null?f.specialty:(r.specialty||null),
    description:f.description!=null?f.description:(r.description||null),
    working_hours:f.working_hours!=null?f.working_hours:(r.working_hours||null),
    image_url:Object.prototype.hasOwnProperty.call(f,'image_url')?f.image_url:(r.image_url||null),
    contact:{phone:Object.prototype.hasOwnProperty.call(con,'phone')?con.phone:((r.contact||{}).phone||null),
             website:Object.prototype.hasOwnProperty.call(con,'website')?con.website:((r.contact||{}).website||null),
             facebook:Object.prototype.hasOwnProperty.call(con,'facebook')?con.facebook:((r.contact||{}).facebook||null)},
    location:area==='city-mahalla'
      ?{area_type:'city',village_id:null,address_text:loc.address_text!=null?loc.address_text:((r.location||{}).address_text||null),
        coordinates:loc.coordinates!=null?loc.coordinates:((r.location||{}).coordinates||null),
        google_maps_url:loc.google_maps_url!=null?loc.google_maps_url:((r.location||{}).google_maps_url||null)}
      :{area_type:'village',village_id:area,address_text:loc.address_text!=null?loc.address_text:((r.location||{}).address_text||null),
        coordinates:loc.coordinates!=null?loc.coordinates:((r.location||{}).coordinates||null),
        google_maps_url:loc.google_maps_url!=null?loc.google_maps_url:((r.location||{}).google_maps_url||null)}};
}
function toggleBizActive(r,activate){
  var fields=currentBizFields(r);fields.active=activate;
  var doSave=function(){saveOverride({business_id:r.id,action:'edit',fields:fields,note:(OV[r.id]||{}).note||null},
    activate?('أُعيد نشر «'+r.name_ar+'»'):('أُخفي «'+r.name_ar+'» وأُلغي نشره'))};
  if(activate){doSave();return}
  confirmBox('إخفاء نشاط وإلغاء نشره','سيُزال «'+r.name_ar+'» من الموقع والبحث وخريطة الموقع بعد النشر (دقائق)، ويبقى ظاهراً هنا بشارة «غير نشط» ويمكن تفعيله في أي وقت. هل تتابع؟','إخفاء وإلغاء النشر')
    .then(function(ok){if(ok)doSave()});
}
function loadOverrides(cb){
  if(ovLoaded){cb();return}
  if(!sb){cb();return}
  sb.from('business_overrides').select('business_id,action,fields,note,updated_at')
    .then(function(r){
      ovLoaded=true;
      if(r.error){ovError=true;toast('تعذر تحميل قرارات التعديل/الحذف — قد تكون هجرة 007 غير مطبقة بعد','bad')}
      else{(r.data||[]).forEach(function(o){OV[o.business_id]=o})}
      cb();
    }).catch(function(){ovLoaded=true;ovError=true;cb()});
}
function renderDeleted(){
  var box=$('biz-deleted'),list=$('biz-deleted-list');if(!box||!dirOK)return;
  var inDir={};dir.recs.forEach(function(r){inDir[r.id]=1});
  var gone=Object.keys(OV).filter(function(id){return OV[id].action==='delete'&&!inDir[id]});
  box.hidden=!gone.length;list.innerHTML='';
  gone.sort().forEach(function(id){var o=OV[id];
    var row=el('div','li');
    var nm=(o.fields&&o.fields.name_ar)||id;
    row.innerHTML='<span class="li-t">'+esc(nm)+'<span class="ov-badge del">محذوف إدارياً</span></span><span class="li-m"><span class="mute small ltr">'+esc(id)+'</span></span>';
    var b=el('button','btn sm','استرجاع الأصل');b.type='button';
    b.disabled=!canEdit();b.addEventListener('click',function(){restoreBiz({id:id,name_ar:nm})});
    row.querySelector('.li-m').appendChild(b);list.appendChild(row)});
}
function ovNotice(started,what){
  if(started)toast(what+' — بدأ النشر فوراً وسيظهر أثره بعد البناء والفحص الحي (دقائق)');
  else toast(what+' — سيُطبَّق في التشغيل المجدول خلال 5 دقائق','bad');
}
function saveOverride(row,what,done){
  row.updated_at=new Date().toISOString();
  var em=$('who').textContent;if(em)row.updated_by=em;
  sb.from('business_overrides').upsert(row,{onConflict:'business_id'}).select()
    .then(function(r){
      if(r.error){toast('تعذر الحفظ: '+(r.error.message||'خطأ'),'bad');if(done)done(false);return}
      OV[row.business_id]=row;renderBiz();
      triggerPublish('admin-override').then(function(s){ovNotice(s,what)});
      if(done)done(true);
    }).catch(function(){toast('تعذر الاتصال. حاول مرة أخرى.','bad');if(done)done(false)});
}
function openBizEdit(r){
  beCurrent=r;var ov=OV[r.id],f=(ov&&ov.action==='edit'&&ov.fields)||{};
  var cat=$('be-cat');cat.innerHTML='';
  dir.cats.forEach(function(c){var o=el('option',null,c.name_ar);o.value=c.slug;cat.appendChild(o)});
  var area=$('be-area');area.innerHTML='';
  var oc=el('option',null,'مدينة المحلة الكبرى');oc.value='city-mahalla';area.appendChild(oc);
  dir.villages.slice().sort(function(a,b){return a.name_ar.localeCompare(b.name_ar,'ar')})
    .forEach(function(v){var o=el('option',null,'قرية '+v.name_ar);o.value=v.id;area.appendChild(o)});
  var loc=f.location||{},con=f.contact||{};
  $('be-name').value=f.name_ar||r.name_ar||'';
  cat.value=f.category_slug||r.category_slug||'';
  $('be-specialty').value=f.specialty!=null?f.specialty:(r.specialty||'');
  area.value=loc.area_type==='village'?loc.village_id:(loc.area_type==='city'?'city-mahalla':(r._vid||'city-mahalla'));
  $('be-address').value=loc.address_text!=null?loc.address_text:((r.location||{}).address_text||'');
  $('be-phone').value=con.phone!=null?con.phone:((r.contact||{}).phone||'');
  $('be-phone-show').checked=phoneShowDefault(r,f,con);
  $('be-desc').value=f.description!=null?f.description:(r.description||'');
  $('be-website').value=con.website!=null?con.website:((r.contact||{}).website||'');
  $('be-facebook').value=con.facebook!=null?con.facebook:((r.contact||{}).facebook||'');
  $('be-hours').value=f.working_hours!=null?f.working_hours:(r.working_hours||'');
  $('be-image').value='';bizImagePreview(bizImageUrl(r));
  setMsg('be-msg','');
  var d=$('biz-edit');if(d.showModal)d.showModal();$('be-name').focus();
}
$('be-image').addEventListener('change',function(){var file=this.files&&this.files[0];
 if(!file){bizImagePreview(beCurrent?bizImageUrl(beCurrent):'');return}
 var err=blogImageError(file);if(err){setMsg('be-msg',err);this.value='';return}
 setMsg('be-msg','');bizImagePreview(URL.createObjectURL(file))});
$('be-cancel').addEventListener('click',function(){$('biz-edit').close()});
$('be-form').addEventListener('submit',function(ev){
  ev.preventDefault();if(!beCurrent)return;
  var name=$('be-name').value.trim(),cat=$('be-cat').value,area=$('be-area').value;
  if(!name||!cat||!area){setMsg('be-msg','الاسم والقطاع والمنطقة حقول إلزامية.');return}
  var web=$('be-website').value.trim(),fb=$('be-facebook').value.trim();
  if((web&&!/^https?:\/\//.test(web))||(fb&&!/^https?:\/\//.test(fb))){
    setMsg('be-msg','روابط الموقع وفيسبوك يجب أن تبدأ بـ https://');return}
  var fields={name_ar:name,category_slug:cat,
    phone_consent:$('be-phone-show').checked,
    specialty:$('be-specialty').value.trim()||null,
    description:$('be-desc').value.trim()||null,
    working_hours:$('be-hours').value.trim()||null,
    contact:{phone:$('be-phone').value.trim()||null,website:web||null,facebook:fb||null},
    location:area==='city-mahalla'
      ?{area_type:'city',village_id:null,address_text:$('be-address').value.trim()||null}
      :{area_type:'village',village_id:area,address_text:$('be-address').value.trim()||null}};
  if(isInactive(beCurrent))fields.active=false; /* editing keeps it inactive */
  var oldImage=bizImageUrl(beCurrent),file=$('be-image').files&&$('be-image').files[0];
  var err=blogImageError(file);if(err){setMsg('be-msg',err);return}
  var b=$('be-save');b.disabled=true;
  var doSave=function(){
    saveOverride({business_id:beCurrent.id,action:'edit',fields:fields,note:(OV[beCurrent.id]||{}).note||null},
      'حُفظ تعديل «'+name+'»',function(ok){b.disabled=false;
        if(ok){if(oldImage&&oldImage!==fields.image_url)bizDeleteStoredImage(oldImage);$('biz-edit').close()}})};
  if(file){setMsg('be-msg','جارٍ رفع الصورة…');
    bizUploadImage(file,beCurrent.id).then(function(url){fields.image_url=url;doSave()})
      .catch(function(e){b.disabled=false;setMsg('be-msg',e.message)})}
  else{fields.image_url=$('be-image-remove').checked?null:(oldImage||null);doSave()}
});
function openBizDelete(r){
  bdCurrent=r;$('bd-name').textContent=r.name_ar;
  $('bd-reason').value='';$('bd-confirm').value='';setMsg('bd-msg','');
  var d=$('biz-delete');if(d.showModal)d.showModal();$('bd-confirm').focus();
}
$('bd-cancel').addEventListener('click',function(){$('biz-delete').close()});
$('bd-form').addEventListener('submit',function(ev){
  ev.preventDefault();if(!bdCurrent)return;
  if($('bd-confirm').value.trim()!==String(bdCurrent.name_ar||'').trim()){
    setMsg('bd-msg','اكتب اسم النشاط كما هو للتأكيد.');return}
  var b=$('bd-save');b.disabled=true;
  saveOverride({business_id:bdCurrent.id,action:'delete',
      fields:{name_ar:bdCurrent.name_ar},note:$('bd-reason').value.trim()||null},
    'حُذف «'+bdCurrent.name_ar+'» إدارياً',
    function(ok){b.disabled=false;if(ok)$('biz-delete').close()});
});
function restoreBiz(r){
  confirmBox('استرجاع الأصل','سيُلغى قرار التعديل/الحذف عن «'+r.name_ar+'» ويعود النشاط كما كان في المصدر بعد النشر. هل تتابع؟','استرجاع')
  .then(function(ok){if(!ok)return;
    sb.from('business_overrides').delete().eq('business_id',r.id).select()
      .then(function(x){
        if(x.error){toast('تعذر الاسترجاع: '+(x.error.message||'خطأ'),'bad');return}
        delete OV[r.id];renderBiz();
        triggerPublish('admin-override').then(function(s){ovNotice(s,'أُلغي القرار عن «'+r.name_ar+'»')});
      }).catch(function(){toast('تعذر الاتصال. حاول مرة أخرى.','bad')})});
}

$('b-search').addEventListener('input',debounce(function(){B.q=this.value.trim();B.page=1;renderBiz()},150));
['cat','area','ver','act','phone','coords','facebook','sort'].forEach(function(k){$('b-'+k).addEventListener('change',function(){B[k]=this.value;B.page=1;renderBiz()})});

/* categories */
function renderCats(){
  var tb=$('c-rows');tb.innerHTML='';if(!dirOK){tb.innerHTML='<tr><td colspan="4">تعذر تحميل البيانات.</td></tr>';return}
  dir.cats.slice().sort(function(a,b){return a.sort_order-b.sort_order}).forEach(function(c){var tr=el('tr');
    tr.innerHTML='<td data-label="القطاع" class="nm">'+esc(c.name_ar)+'<br><span class="mute small ltr">'+esc(c.name_en||'')+'</span></td><td data-label="التصنيفات الفرعية">'+num((c.subcategories||[]).length)+'</td><td data-label="الأنشطة">'+num(c.n)+'</td><td data-label=""><a class="btn sm" href="#/businesses">عرض الأنشطة</a></td>';
    tr.querySelector('a').addEventListener('click',function(){B.cat=c.slug;B.page=1;$('b-cat').value=c.slug});tb.appendChild(tr)});
}

/* locations */
function renderLocs(){
  renderAdminVillages();
  if(!dirOK){$('l-rows').innerHTML='<tr><td colspan="5">تعذر تحميل البيانات.</td></tr>';return}
  var s=$('l-stats');s.innerHTML='';
  s.appendChild(stat('وحدة محلية',num(dir.units.length)));s.appendChild(stat('قرية',num(dir.villages.length)));
  s.appendChild(stat('أنشطة في المدينة',num(dir.recs.filter(function(r){return !r._vid}).length)));
  s.appendChild(stat('أنشطة في القرى',num(dir.recs.filter(function(r){return r._vid}).length)));
  var q=norm($('l-search').value);
  var l=dir.villages.filter(function(v){return !q||norm(v.name_ar+' '+(v.local_unit||'')).indexOf(q)>=0}).sort(function(a,b){return (a.local_unit?0:1)-(b.local_unit?0:1)||String(a.local_unit||'').localeCompare(String(b.local_unit||''),'ar')||a.name_ar.localeCompare(b.name_ar,'ar')});
  var tb=$('l-rows');tb.innerHTML='';
  l.forEach(function(v){var tr=el('tr');var conf=(v.sources&&v.sources.length)?'':'';
    tr.innerHTML='<td data-label="القرية" class="nm">'+esc(v.name_ar)+'</td><td data-label="الوحدة المحلية">'+esc(v.local_unit||'—')+'</td><td data-label="الأنشطة">'+num(v.n)+'</td><td data-label="التوثيق">'+esc({verified_official:'مؤكد رسمياً',reported_secondary:'مصدر ثانوي'}[v.verification_status]||'—')+'</td><td data-label=""><a class="btn sm" target="_blank" rel="noopener" href="../village/'+encodeURIComponent(v.id)+'/">الصفحة العامة<span class="sr"> لـ '+esc(v.name_ar)+'</span></a></td>';tb.appendChild(tr)});
  $('l-empty').hidden=l.length>0;if(!l.length)$('l-empty').innerHTML='<strong>لا نتائج</strong>';
}
$('l-search').addEventListener('input',debounce(renderLocs,120));
/* admin villages: add/edit/deactivate village or hamlet (migration 010) */
var LV={editing:null};
function lvMsg(t,bad){var m=$('lv-msg');m.textContent=t||'';m.className='msg'+(bad?' bad':'')}
function renderAdminVillages(){
  var host=$('lv-admin-list');if(!host)return;host.innerHTML='';
  var rows=window.__adminVillages||[];
  if(!canEdit()){$('lv-add').hidden=true}
  var unitSel=$('lv-unit');
  if(unitSel&&!unitSel.options.length&&dirOK){
    unitSel.appendChild(el('option',null,'— بدون وحدة محلية —')).value='';
    dir.units.slice().sort(function(a,b){return a.name_ar.localeCompare(b.name_ar,'ar')})
      .forEach(function(u){var o=el('option',null,u.name_ar);o.value=u.id;unitSel.appendChild(o)});}
  if(!rows.length){host.appendChild(el('p','mute','لا قرى أو عزب مضافة من اللوحة بعد.'));return}
  rows.forEach(function(r){
    var line=el('div','toolbar');
    line.appendChild(el('strong',null,(r.type==='hamlet'?'عزبة ':'قرية ')+r.name_ar));
    line.appendChild(el('span','pill',r.is_active?'نشطة':'موقوفة'));
    if(r.local_unit_name)line.appendChild(el('span','mute',r.local_unit_name));
    if(canEdit()){
      var eb=el('button','btn sm','تعديل');eb.type='button';
      eb.addEventListener('click',function(){
        LV.editing=r.id;$('lv-form-title').textContent='تعديل: '+r.name_ar;
        $('lv-name').value=r.name_ar;$('lv-type').value=r.type;
        $('lv-unit').value=r.local_unit_id||'';
        $('lv-lat').value=r.lat==null?'':r.lat;$('lv-lon').value=r.lon==null?'':r.lon;
        $('lv-save').textContent='حفظ ونشر';$('lv-cancel').hidden=false;
        $('lv-name').focus();window.scrollTo(0,0)});
      line.appendChild(eb);
      var tb=el('button','btn sm',r.is_active?'إيقاف':'تفعيل');tb.type='button';
      tb.addEventListener('click',function(){
        var n=dirOK?dir.recs.filter(function(x){return x._vid===r.id}).length:0;
        if(r.is_active&&n>0){lvMsg('لا يمكن إيقاف «'+r.name_ar+'» لأن بها '+num(n)+' نشاطاً — انقل الأنشطة إلى منطقة أخرى أولاً.',true);return}
        confirmBox(r.is_active?'إيقاف القرية':'تفعيل القرية',
          (r.is_active?'ستختفي «':'ستعود «')+r.name_ar+'» '+(r.is_active?'من الموقع وقوائم المناطق بعد النشر.':'إلى الموقع وقوائم المناطق بعد النشر.'),
          r.is_active?'إيقاف':'تفعيل').then(function(ok){if(!ok)return;
          sb.from('admin_villages').update({is_active:!r.is_active,updated_at:new Date().toISOString()})
            .eq('id',r.id).select().then(function(x){
              if(x.error||!x.data||!x.data.length){lvMsg('تعذر التنفيذ: '+((x.error||{}).message||'صلاحيات'),true);return}
              r.is_active=!r.is_active;renderAdminVillages();
              triggerPublish('admin-village').then(function(started){
                lvMsg(started?'بدأ النشر فوراً — يظهر التغيير خلال دقائق.':'حُفظ — سيُنشر في التشغيل المجدول خلال 5 دقائق.')});
            }).catch(function(){lvMsg('تعذر الاتصال.',true)})})});
      line.appendChild(tb);}
    host.appendChild(line)});
}
$('lv-cancel').addEventListener('click',function(){
  LV.editing=null;$('lv-add').reset();$('lv-form-title').textContent='إضافة قرية أو عزبة';
  $('lv-save').textContent='إضافة ونشر';$('lv-cancel').hidden=true;lvMsg('')});
$('lv-add').addEventListener('submit',function(ev){
  ev.preventDefault();if(!canEdit()){lvMsg('هذا الإجراء للمالك والمحرر فقط.',true);return}
  var name=$('lv-name').value.trim();
  if(name.length<2){lvMsg('اكتب اسم القرية أو العزبة.',true);return}
  var dup=(dirOK?dir.villages:[]).some(function(v){
    return norm(v.name_ar)===norm(name)&&v.id!==LV.editing});
  if(dup){lvMsg('يوجد مكان بنفس الاسم في الدليل أصلاً — لا تكرار.',true);return}
  var lat=$('lv-lat').value.trim(),lon=$('lv-lon').value.trim();
  if((lat==='')!==(lon==='')){lvMsg('الإحداثيات: اكتب خط العرض والطول معاً أو اتركهما فارغين.',true);return}
  var la=lat===''?null:parseFloat(lat),lo=lon===''?null:parseFloat(lon);
  if(la!==null&&(isNaN(la)||isNaN(lo)||la<29||la>32||lo<30||lo>33)){
    lvMsg('إحداثيات غير صالحة لمنطقة المحلة الكبرى.',true);return}
  var unitId=$('lv-unit').value||null;
  var unit=unitId&&dirOK?dir.units.filter(function(u){return u.id===unitId})[0]:null;
  var row={name_ar:name,type:$('lv-type').value,local_unit_id:unitId,
    local_unit_name:unit?unit.name_ar:null,lat:la,lon:lo,
    updated_at:new Date().toISOString()};
  var b=$('lv-save');b.disabled=true;lvMsg('جارٍ الحفظ…');
  var q=LV.editing?sb.from('admin_villages').update(row).eq('id',LV.editing).select()
    :sb.from('admin_villages').insert(Object.assign({created_by:(myEmail||null)},row)).select();
  q.then(function(x){b.disabled=false;
    if(x.error||!x.data||!x.data.length){
      lvMsg('تعذر الحفظ: '+((x.error||{}).message||'قد تحتاج هجرة 010 إلى تطبيق بعد.'),true);return}
    var saved=x.data[0];
    window.__adminVillages=window.__adminVillages||[];
    var i=window.__adminVillages.findIndex(function(r){return r.id===saved.id});
    if(i>=0)window.__adminVillages[i]=saved;else window.__adminVillages.push(saved);
    if(dirOK&&!dir.villages.some(function(v){return v.id===saved.id}))
      dir.villages.push({id:saved.id,name_ar:saved.name_ar,local_unit:saved.local_unit_name,
        verification_status:'reported_secondary',source_admin:true,n:0});
    LV.editing=null;$('lv-add').reset();$('lv-cancel').hidden=true;
    $('lv-form-title').textContent='إضافة قرية أو عزبة';$('lv-save').textContent='إضافة ونشر';
    renderAdminVillages();renderLocs();
    triggerPublish('admin-village').then(function(started){
      lvMsg(started?'حُفظ وبدأ النشر فوراً — تظهر «'+saved.name_ar+'» في الموقع وقوائم المناطق خلال دقائق.'
        :'حُفظ — سيُنشر في التشغيل المجدول خلال 5 دقائق.')});
  }).catch(function(){b.disabled=false;lvMsg('تعذر الاتصال.',true)})});


/* notifications & health (server-enforced: RLS + admin-only RPCs; this UI only displays) */
var N={rows:[],health:{},db:'unknown',attempts:{}};
var NST={pending:'معلّق',processing:'قيد المعالجة',sent:'مُرسل',failed:'فشل (سيعاد)',dead_letter:'يحتاج تدخلاً'};
var NTY={admin_new_request:'إشعار للإدارة',submitter_confirmation:'تأكيد للمستخدم'};
var HST={connected:'متصل',degraded:'متدهور',unavailable:'غير متاح مؤقتاً',recovering:'قيد الاستعادة',unknown:'غير معروف'};
function ndt(s){if(!s)return '—';try{return new Date(s).toLocaleString('ar-EG',{dateStyle:'medium',timeStyle:'short'})}catch(e){return s}}
function renderNotif(){
  setMsg('n-msg','');
  var cfgUrl=sb&&sb.supabaseUrl;
  var probe=cfgUrl?fetch(cfgUrl.replace(/\/$/,'')+'/functions/v1/process-queue?mode=health',{headers:{apikey:sb.supabaseKey,Authorization:'Bearer '+sb.supabaseKey}}).then(function(r){return r.ok?r.json():Promise.reject()}).catch(function(){return null}):Promise.resolve(null);
  Promise.all([
    sb.from('notification_queue').select('id,request_no,type,recipient,status,retry_count,last_error,created_at,last_attempt_at,next_retry_at,sent_at').order('created_at',{ascending:false}).limit(500),
    sb.from('service_health').select('*'),probe
  ]).then(function(a){
    if(a[0].error||a[1].error){N.db='unavailable';setMsg('n-msg','تعذر تحميل الإشعارات. تحقق من اتصال قاعدة البيانات أو من تسجيل الدخول.');paintNotif();return}
    N.rows=a[0].data||[];N.health={};(a[1].data||[]).forEach(function(h){N.health[h.component]=h});
    N.db=a[2]?'connected':'degraded'; /* reachable DB but health endpoint failing = degraded */
    paintNotif();
  }).catch(function(){N.db='unavailable';setMsg('n-msg','تعذر الاتصال بقاعدة البيانات.');paintNotif()});
}
function paintNotif(){
  var hb=$('n-health');hb.innerHTML='';
  var dbS=N.db==='unavailable'?'unavailable':(N.health.database?N.health.database.state:N.db);
  var mS=N.health.mail?N.health.mail.state:'unknown';
  function hk(label,st,h){var d=el('div','kpi'+(st==='connected'?'':' hot'));d.appendChild(el('span','kpi-l',label));d.appendChild(el('strong','kpi-v',HST[st]||st));
    d.appendChild(el('span','kpi-s',h?('آخر نجاح: '+ndt(h.last_ok_at)+(h.last_fail_at?' · آخر انقطاع: '+ndt(h.last_fail_at):'')):''));hb.appendChild(d)}
  hk('قاعدة البيانات (Supabase)',dbS,N.health.database);hk('خدمة البريد (Spacemail)',mS,N.health.mail);
  var c={sent:0,pend:0,failed:0,dead:0};N.rows.forEach(function(r){if(r.status==='sent')c.sent++;else if(r.status==='pending'||r.status==='processing')c.pend++;else if(r.status==='failed')c.failed++;else if(r.status==='dead_letter')c.dead++});
  var cb=$('n-counts');cb.innerHTML='';
  [['مُرسلة',c.sent,''],['معلّقة',c.pend,''],['فاشلة (ستُعاد)',c.failed,c.failed?'hot':''],['تحتاج تدخلاً',c.dead,c.dead?'hot':'']].forEach(function(x){var d=el('div','kpi '+x[2]);d.appendChild(el('span','kpi-l',x[0]));d.appendChild(el('strong','kpi-v',num(x[1])));cb.appendChild(d)});
  var sent=N.rows.filter(function(r){return r.sent_at}).sort(function(a,b){return a.sent_at<b.sent_at?1:-1})[0];
  $('n-lastok').textContent=sent?ndt(sent.sent_at):'—';
  var er=N.rows.filter(function(r){return r.last_error}).sort(function(a,b){return (a.last_attempt_at||'')<(b.last_attempt_at||'')?1:-1})[0];
  $('n-lasterr').textContent=er?(er.request_no+': '+er.last_error):(N.health.mail&&N.health.mail.last_error)||'—';
  var warn=[];if(dbS!=='connected')warn.push('قاعدة البيانات: '+(HST[dbS]||dbS));if(mS!=='connected'&&mS!=='unknown')warn.push('خدمة البريد: '+(HST[mS]||mS));if(c.dead)warn.push(num(c.dead)+' إشعار يحتاج تدخلاً');
  var al=$('n-alert');al.hidden=!warn.length;al.textContent=warn.join(' · ');var na=$('nav-alert');if(na)na.hidden=!warn.length;
  paintNotifRows();
}
function paintNotifRows(){
  var st=$('n-status').value,f=$('n-from').value,t=$('n-to').value;
  var l=N.rows.filter(function(r){if(st&&r.status!==st)return false;var d=(r.created_at||'').slice(0,10);if(f&&d<f)return false;if(t&&d>t)return false;return true});
  var tb=$('n-body');tb.innerHTML='';$('n-empty').hidden=l.length>0;
  l.forEach(function(r){var tr=document.createElement('tr');
    function td(label,txt,cls){var x=document.createElement('td');x.setAttribute('data-label',label);if(cls)x.className=cls;x.textContent=txt;tr.appendChild(x);return x}
    td('رقم الطلب',r.request_no,'ltr');td('النوع',NTY[r.type]||r.type);td('المستلم',r.recipient,'ltr');td('الحالة',NST[r.status]||r.status);td('المحاولات',num(r.retry_count));td('التاريخ',ndt(r.created_at));
    var a=document.createElement('td');a.setAttribute('data-label','');
    var b1=el('button','btn sm','التفاصيل والمحاولات');b1.type='button';b1.addEventListener('click',function(){showAttempts(r)});a.appendChild(b1);
    if(canEdit()&&r.status!=='sent'&&r.status!=='processing'){var b2=el('button','btn sm','إعادة الإرسال');b2.type='button';b2.addEventListener('click',function(){retryOne(r,b2)});a.appendChild(b2)}
    tr.appendChild(a);tb.appendChild(tr)});
}
function retryOne(r,btn){btn.disabled=true;sb.rpc('admin_retry_notification',{p_id:r.id}).then(function(x){btn.disabled=false;
  if(x.error){toast('تعذر تنفيذ الإجراء (صلاحيات أو اتصال)','bad');return}
  toast(x.data==='queued'?'أُضيف للإرسال، يُعالج خلال دقيقة':'لا يمكن إعادة هذا الإشعار','ok');renderNotif()}).catch(function(){btn.disabled=false;toast('تعذر الاتصال','bad')})}
function showAttempts(r){
  sb.from('notification_attempts').select('attempted_at,ok,error,duration_ms').eq('notification_id',r.id).order('attempted_at',{ascending:false}).limit(50).then(function(x){
    var lines=[];lines.push('الحالة: '+(NST[r.status]||r.status)+' · المحاولات: '+r.retry_count);if(r.next_retry_at&&r.status!=='sent'&&r.status!=='dead_letter')lines.push('المحاولة التالية: '+ndt(r.next_retry_at));if(r.last_error)lines.push('آخر خطأ: '+r.last_error);
    if(x.error)lines.push('تعذر تحميل سجل المحاولات');else if(!(x.data||[]).length)lines.push('لا محاولات مسجلة بعد');else x.data.forEach(function(a){lines.push(ndt(a.attempted_at)+' — '+(a.ok?'نجاح':'فشل'+(a.error?': '+a.error:''))+(a.duration_ms!=null?' ('+a.duration_ms+'ms)':''))});
    $('dlg-t').textContent='سجل المحاولات: '+r.request_no;var b=$('dlg-b');b.textContent='';lines.forEach(function(s){b.appendChild(el('p',null,s))});
    if($('dlg').showModal)$('dlg').showModal();else toast(lines.join(' | '))});
}
$('n-refresh').addEventListener('click',renderNotif);
['n-status','n-from','n-to'].forEach(function(i){$('n-'+i.slice(2)).addEventListener('change',paintNotifRows)});
$('n-requeue').addEventListener('click',function(){if(!canEdit()){toast('هذا الإجراء للمالك والمحرر فقط','bad');return}var b=this;b.disabled=true;sb.rpc('admin_requeue_pending').then(function(x){b.disabled=false;
  if(x.error){toast('تعذر تنفيذ الإجراء','bad');return}toast('تمت جدولة '+num(x.data||0)+' إشعار للمعالجة خلال دقيقة');renderNotif()}).catch(function(){b.disabled=false;toast('تعذر الاتصال','bad')})});

/* users & roles (owner only; server enforces via admin-users function) */
function invokeUsers(body){
  if(!sb||!sb.functions||!sb.functions.invoke)return Promise.resolve(null);
  return sb.functions.invoke('admin-users',{body:body})
    .then(function(r){return (r&&!r.error)?r.data:null}).catch(function(){return null});
}
function userErr(d){
  var m={cannot_modify_self:'لا يمكنك إزالة أو تعطيل أو تخفيض حسابك بنفسك.',
    last_owner:'لا يمكن إزالة آخر مالك نشط.',invite_failed:'تعذر إرسال الدعوة — تحقق من البريد أو أنه مسجل أصلاً.',
    invalid_email_or_role:'بريد أو دور غير صالح.',forbidden:'هذا القسم للمالك فقط.',
    reset_failed:'تعذر إرسال رابط كلمة المرور — قد يكون تجاوز حد الإرسال، حاول بعد قليل.',
    user_not_found:'المستخدم غير موجود في القائمة.'};
  return (d&&m[d.error])||'تعذر تنفيذ الإجراء. قد تحتاج دالة إدارة المستخدمين إلى نشر بعد التحديث.';
}
function renderUsers(){
  setMsg('u-msg','جارٍ التحميل…',true);
  invokeUsers({action:'list'}).then(function(d){
    var tb=$('u-rows');tb.innerHTML='';
    if(!d||!d.ok){setMsg('u-msg',userErr(d));$('u-empty').hidden=false;
      $('u-empty').innerHTML='<strong>تعذر تحميل المستخدمين</strong>';return}
    setMsg('u-msg','');
    var users=d.users||[];
    $('u-empty').hidden=users.length>0;
    if(!users.length)$('u-empty').innerHTML='<strong>لا مستخدمين بعد</strong><p>أضف أول مستخدم من النموذج أعلاه.</p>';
    users.forEach(function(u){
      var tr=el('tr'),self=u.email===myEmail;
      tr.innerHTML='<td data-label="البريد" class="ltr nm">'+esc(u.email)+(self?' (أنت)':'')+'</td>'+
        '<td data-label="الدور"></td>'+
        '<td data-label="الحالة">'+(u.is_active?'<span class="vs ok">نشط</span>':'<span class="vs">معطّل</span>')+'</td>'+
        '<td data-label="أُضيف">'+esc(fdate(u.created_at))+'</td>'+
        '<td data-label="إجراءات"><span class="row-actions"></span></td>';
      var sel=el('select');sel.setAttribute('aria-label','دور '+u.email);
      Object.keys(ROLE_AR).forEach(function(k){var o=el('option',null,ROLE_AR[k]);o.value=k;if(k===u.role)o.selected=true;sel.appendChild(o)});
      sel.disabled=self;
      sel.addEventListener('change',function(){
        var nr=sel.value;sel.disabled=true;
        invokeUsers({action:'set_role',user_id:u.user_id,role:nr}).then(function(x){
          sel.disabled=self;
          if(x&&x.ok){toast('تم تغيير دور '+u.email+' إلى '+ROLE_AR[nr]);renderUsers()}
          else{toast(userErr(x),'bad');sel.value=u.role}});
      });
      tr.children[1].appendChild(sel);
      var act=tr.querySelector('.row-actions');
      var tb2=el('button','btn sm',u.is_active?'تعطيل':'تفعيل');tb2.type='button';tb2.disabled=self;
      tb2.addEventListener('click',function(){
        var go2=u.is_active?confirmBox('تعطيل مستخدم','سيُمنع '+u.email+' من الدخول إلى اللوحة فوراً. هل تتابع؟','تعطيل'):Promise.resolve(true);
        go2.then(function(ok){if(!ok)return;tb2.disabled=true;
          invokeUsers({action:'set_active',user_id:u.user_id,is_active:!u.is_active}).then(function(x){
            if(x&&x.ok){toast(u.is_active?'تم التعطيل':'تم التفعيل');renderUsers()}
            else{tb2.disabled=self;toast(userErr(x),'bad')}})});
      });
      act.appendChild(tb2);
      var db=el('button','btn sm danger','حذف');db.type='button';db.disabled=self;
      db.addEventListener('click',function(){
        confirmBox('حذف مستخدم','سيُحذف حساب '+u.email+' نهائياً ويفقد الدخول إلى اللوحة. هل تتابع؟','حذف نهائي').then(function(ok){
          if(!ok)return;db.disabled=true;
          invokeUsers({action:'delete',user_id:u.user_id}).then(function(x){
            if(x&&x.ok){toast('تم حذف المستخدم');renderUsers()}
            else{db.disabled=self;toast(userErr(x),'bad')}})});
      });
      act.appendChild(db);
      var rb=el('button','btn sm','رابط كلمة المرور');rb.type='button';
      rb.title='إرسال رابط تعيين/تغيير كلمة المرور بالبريد إلى '+u.email;
      rb.addEventListener('click',function(){
        confirmBox('إرسال رابط كلمة المرور','سيصل '+u.email+' بريد فيه رابط لتعيين كلمة مرور جديدة بنفسه. هل تتابع؟','إرسال الرابط').then(function(ok){
          if(!ok)return;rb.disabled=true;
          invokeUsers({action:'reset_password',user_id:u.user_id}).then(function(x){
            rb.disabled=false;
            if(x&&x.ok)toast('أُرسل رابط تعيين كلمة المرور إلى '+u.email);
            else toast(userErr(x),'bad')})});
      });
      act.appendChild(rb);
      tb.appendChild(tr);
    });
  });
}
$('u-refresh').addEventListener('click',renderUsers);
$('u-add').addEventListener('submit',function(ev){
  ev.preventDefault();
  var email=$('u-email').value.trim(),role=$('u-role').value;
  if(!email){setMsg('u-msg','أدخل البريد الإلكتروني.');return}
  var b=$('u-add-btn');b.disabled=true;b.textContent='جارٍ إرسال الدعوة…';setMsg('u-msg','');
  invokeUsers({action:'create',email:email,role:role}).then(function(d){
    b.disabled=false;b.textContent='إرسال دعوة';
    if(d&&d.ok){$('u-email').value='';toast('أُرسلت دعوة إلى '+email+' بدور '+ROLE_AR[role]);
      setMsg('u-msg','أُرسلت الدعوة — سيضع المستخدم كلمة مروره من رابط البريد.',true);renderUsers()}
    else setMsg('u-msg',userErr(d));
  });
});
/* own password: set/change directly for the signed-in account only.
   Other users get a recovery email (reset_password) and set their own. */
$('u-pass').addEventListener('submit',function(ev){
  ev.preventDefault();
  var p1=$('u-pass1').value,p2=$('u-pass2').value;
  if(p1.length<8){setMsg('u-pass-msg','كلمة المرور يجب ألا تقل عن 8 أحرف.');return}
  if(p1!==p2){setMsg('u-pass-msg','كلمتا المرور غير متطابقتين.');return}
  var b=$('u-pass-btn');b.disabled=true;b.textContent='جارٍ الحفظ…';setMsg('u-pass-msg','');
  sb.auth.updateUser({password:p1}).then(function(r){
    b.disabled=false;b.textContent='حفظ كلمة المرور';
    if(r.error){setMsg('u-pass-msg','تعذر حفظ كلمة المرور. سجّل الدخول من جديد وحاول مرة أخرى.');return}
    $('u-pass1').value='';$('u-pass2').value='';
    setMsg('u-pass-msg','تم تعيين كلمة المرور لحسابك الحالي.',true);
    toast('تم تعيين كلمة المرور');
  }).catch(function(){b.disabled=false;b.textContent='حفظ كلمة المرور';setMsg('u-pass-msg','تعذر الاتصال. حاول مرة أخرى.')});
});

/* Excel import («استيراد الأنشطة», owner/editor): template download, upload,
   preview with per-row validation + duplicate flags, then chosen valid rows
   go to RPC import_requests (migration 009) which re-validates server-side
   and inserts them as جديد requests — never direct publishing. Parsing and
   validation live in import-core.mjs (unit-tested, no external library). */
var impCore=null,impResult=null,impSel={};
function renderImport(){
  if(!impCore)import('./import-core.mjs?v=20270101-4').then(function(m){impCore=m})
    .catch(function(){setMsg('imp-msg','تعذر تحميل وحدة الاستيراد. حدّث الصفحة.')});
}
function impAreaLabel(a){
  if(a==='city-mahalla')return 'مدينة المحلة الكبرى';
  var v=dir&&dir.villages.filter(function(x){return x.id===a})[0];
  return v?v.name_ar:a;
}
function impCount(){
  var n=Object.keys(impSel).length;
  $('imp-count').textContent=n?('المختار للاستيراد: '+num(n)+' صف'):'';
  $('imp-run').disabled=!n;
}
function impPreview(res){
  impResult=res;impSel={};
  var tb=$('imp-rows');tb.innerHTML='';
  $('imp-result').innerHTML='';
  if(res.fatal){
    $('imp-wrap').hidden=true;$('imp-actions').hidden=true;
    $('imp-summary').textContent='';setMsg('imp-msg',res.fatal);return;
  }
  setMsg('imp-msg','');
  $('imp-summary').textContent='المعاينة: '+num(res.rows.length)+' صف — سليم '+num(res.valid)+
    '، مكرر '+num(res.duplicates)+'، به أخطاء '+num(res.invalid)+
    '. المكرر والخاطئ لن يُدخل.';
  res.rows.forEach(function(r){
    var tr=el('tr');
    var state=r.ok?'<span class="run-state ok">سليم ✓</span>'
      :'<span class="run-state bad">'+esc(r.errors.concat(r.dupReasons).join('؛ '))+'</span>';
    tr.innerHTML='<td class="chk"><input type="checkbox" aria-label="اختيار الصف '+r.rowNum+'"'+
      (r.ok?' checked':' disabled')+'></td>'+
      '<td data-label="الصف">'+num(r.rowNum)+'</td>'+
      '<td data-label="اسم النشاط" class="nm">'+esc(r.raw.name||'—')+'</td>'+
      '<td data-label="القطاع">'+esc(r.payload?catName(sectorOf(r)):(r.raw.sector||'—'))+'</td>'+
      '<td data-label="المنطقة">'+esc(r.payload?impAreaLabel(r.payload['المنطقة']||r.payload.area_id||r.payload.area):(r.raw.area||'—'))+'</td>'+
      '<td data-label="الهاتف" class="ltr">'+esc(r.raw.phone||'—')+'</td>'+
      '<td data-label="الحالة">'+state+'</td>';
    var chk=tr.querySelector('input');
    if(r.ok)impSel[r.rowNum]=r;
    chk.addEventListener('change',function(){
      if(chk.checked)impSel[r.rowNum]=r;else delete impSel[r.rowNum];impCount()});
    tb.appendChild(tr);
  });
  $('imp-wrap').hidden=false;$('imp-actions').hidden=false;
  $('imp-all').checked=res.valid>0;impCount();
}
$('imp-template').addEventListener('click',function(){
  var b=this;b.disabled=true;
  Promise.all([impCore?Promise.resolve(impCore):import('./import-core.mjs?v=20270101-4'),
               new Promise(function(res){ensureDir(res)})])
  .then(function(a){
    impCore=a[0];
    if(!dirOK)throw new Error('dir');
    var bytes=impCore.buildTemplateXLSX(dir.cats,dir.villages);
    var url=URL.createObjectURL(new Blob([bytes],
      {type:'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'}));
    var link=document.createElement('a');
    link.href=url;link.download='daleel-import-template.xlsx';
    document.body.appendChild(link);link.click();link.remove();
    setTimeout(function(){URL.revokeObjectURL(url)},4000);
    toast('تم تنزيل القالب المخصص');
  }).catch(function(){setMsg('imp-msg','تعذر تجهيز القالب. حدّث الصفحة وحاول مرة أخرى.')})
  .then(function(){b.disabled=false});
});
$('imp-all').addEventListener('change',function(){
  if(!impResult)return;
  impSel={};
  if(this.checked)impResult.rows.forEach(function(r){if(r.ok)impSel[r.rowNum]=r});
  [].forEach.call($('imp-rows').querySelectorAll('input[type=checkbox]'),function(c,i){
    var r=impResult.rows[i];c.checked=!!(r&&r.ok&&impSel[r.rowNum])});
  impCount();
});
$('imp-file').addEventListener('change',function(){
  var f=this.files&&this.files[0];if(!f)return;
  if(!canEdit()){setMsg('imp-msg','الاستيراد للمالك والمحرر فقط.');return}
  setMsg('imp-msg','جارٍ قراءة الملف وفحصه…',true);
  var isCsv=/\.csv$/i.test(f.name);
  var read=isCsv?f.text():f.arrayBuffer();
  Promise.all([impCore?Promise.resolve(impCore):import('./import-core.mjs?v=20270101-4'),
               read,
               new Promise(function(res){ensureDir(res)})])
  .then(function(a){
    impCore=a[0];
    if(!dirOK)throw new Error('تعذر تحميل بيانات الدليل للمقارنة ومنع التكرار. حدّث الصفحة وحاول مرة أخرى.');
    return (isCsv?Promise.resolve(impCore.parseCSV(a[1])):impCore.parseXLSX(a[1]))
      .then(function(table){
        impPreview(impCore.validateImport(table,{
          cats:dir.cats,villages:dir.villages,directory:dir.recs,requests:rows}));
      });
  }).catch(function(e){
    setMsg('imp-msg','تعذر قراءة الملف: '+((e&&e.message)||'صيغة غير مدعومة')+
      ' — تأكد أنه ملف القالب .xlsx أو .csv.');
  });
});
$('imp-run').addEventListener('click',function(){
  var chosen=Object.keys(impSel).map(function(k){return impSel[k]})
    .sort(function(a,b){return a.rowNum-b.rowNum});
  if(!chosen.length)return;
  confirmBox('استيراد '+num(chosen.length)+' نشاط',
    'ستُدخل الصفوف المختارة كطلبات «جديد» في «طلبات الإضافة» لمراجعتك واعتمادك، ولن تُنشر مباشرة. هل تتابع؟',
    'استيراد الآن').then(function(ok){
    if(!ok)return;
    var b=$('imp-run');b.disabled=true;b.textContent='جارٍ الاستيراد…';
    var batch='IMP-'+new Date().toISOString().slice(0,19).replace(/[-:T]/g,'');
    sb.rpc('import_requests',{p_rows:chosen.map(function(r){return r.payload}),p_batch:batch})
    .then(function(r){
      b.textContent='استيراد الصفوف السليمة المختارة';
      if(r.error){
        b.disabled=false;
        setMsg('imp-msg','تعذر الاستيراد: '+(r.error.message||'خطأ')+
          (/import_requests|function|schema cache/i.test(r.error.message||'')
            ?' — قد تكون هجرة 009 غير مطبقة بعد.':''));
        return;
      }
      var d=r.data||{},res=d.results||[];
      var failed=res.filter(function(x){return !x.ok});
      $('imp-result').innerHTML='<p class="msg ok">تم استيراد '+num(d.inserted||0)+
        ' نشاط كطلبات «جديد» (دفعة '+esc(d.batch||batch)+') — راجعها واعتمدها من «طلبات الإضافة».</p>'+
        (failed.length?'<p class="msg bad">رفض الخادم '+num(failed.length)+' صف: '+
          failed.map(function(x){return esc(x.name)+' ('+esc(x.error)+')'}).join('؛ ')+'</p>':'');
      toast('تم الاستيراد: '+num(d.inserted||0)+' طلب جديد');
      impSel={};impCount();loadRequests();
    }).catch(function(){
      b.disabled=false;b.textContent='استيراد الصفوف السليمة المختارة';
      setMsg('imp-msg','تعذر الاتصال. حاول مرة أخرى.');
    });
  });
});

/* blog admin */
var blogPosts=[],blogRepoSlugs={},blogEditing=null,blogStatusFilter='all',blogSearch='',blogSort='new',blogSel={},blogShown=[],blogSuggestions=[],suggestionStatusFilter='all',suggestionSearch='',suggestionSort='new',suggestionSel={},suggestionShown=[];
function blogFilterCounts(sel,items,keyFn){if(!sel)return;Array.prototype.forEach.call(sel.options,function(o){var n=o.value==='all'?items.length:items.filter(function(x){return keyFn(x)===o.value}).length;o.textContent=o.textContent.replace(/ \(\d+\)$/,'')+' ('+n+')'})}

function blogNorm(s){return norm(s||'')}
function blogMatches(q,parts){if(!q)return true;var hay=blogNorm(parts.join(' '));return blogNorm(q).split(/\s+/).filter(Boolean).every(function(w){return hay.indexOf(w)>=0})}
function blogSortItems(items,mode,dateFn){var a=items.slice();a.sort(function(x,y){if(mode==='title')return String(x.title||'').localeCompare(String(y.title||''),'ar');var dx=new Date(dateFn(x)||0).getTime()||0,dy=new Date(dateFn(y)||0).getTime()||0;return mode==='old'?dx-dy:dy-dx});return a}
function blogSummary(id,shown,total,label){var e=$(id);if(e)e.textContent='عرض '+num(shown)+' من '+num(total)+' '+label+(shown!==total?' — الفلتر مفعّل':'')}
function blogBulkBar(prefix,sel,shown){var bar=$(prefix+'-bulk'),n=Object.keys(sel).length;if(!bar)return;bar.hidden=!shown.length;var c=$(prefix+'-sel-count');if(c)c.textContent=n?('تم تحديد '+num(n)):'لا تحديد — حدّد عناصر للإجراءات الجماعية';['publish','hide','delete','reject'].forEach(function(a){var b=$(prefix+'-'+a+'-sel');if(b)b.disabled=!n||!canEdit()});var cs=$(prefix+'-clear-sel');if(cs)cs.disabled=!n}
function blogCheck(sel,key,label,onchange){var c=el('input','blog-check');c.type='checkbox';c.checked=!!sel[key];c.disabled=!canEdit();c.setAttribute('aria-label',label);c.onchange=function(){if(c.checked)sel[key]=true;else delete sel[key];onchange()};return c}
function blogStatusLabel(p){return p.status==='published'?'منشور — ظاهر للزوار':(p.status==='hidden'?'مخفي — غير ظاهر للزوار':'مسودة — غير ظاهرة للزوار')}
var BLOG_IMAGE_TYPES={'image/jpeg':'jpg','image/png':'png','image/webp':'webp','image/gif':'gif','image/avif':'avif'};
function blogImageError(file){if(!file)return '';if(!BLOG_IMAGE_TYPES[file.type])return 'اختر صورة JPG أو PNG أو WebP أو GIF أو AVIF.';if(file.size>5*1024*1024)return 'الصورة أكبر من 5 ميجا — اختر صورة أصغر.';return ''}
function blogImageThumb(url,alt){if(!url||!/^https:\/\//.test(url))return null;var i=el('img');i.src=url;i.alt=alt||'';i.loading='lazy';i.style.cssText='max-width:100%;max-height:200px;border-radius:10px;display:block;margin:6px 0';return i}
function blogUploadImage(file,slug){var path='articles/'+(slug||'article')+'-'+Date.now().toString(36)+'-'+Math.random().toString(36).slice(2,8)+'.'+BLOG_IMAGE_TYPES[file.type];
 return sb.storage.from('blog-images').upload(path,file,{contentType:file.type,cacheControl:'31536000',upsert:false}).then(function(r){
  if(r.error)throw new Error('تعذر رفع الصورة: '+r.error.message+' — تأكد أن هجرة 023 مطبقة.');
  return sb.storage.from('blog-images').getPublicUrl(path).data.publicUrl})}
function blogImagePreview(url){var box=$('blog-image-preview'),img=$('blog-image-img'),rm=$('blog-image-remove');if(!box||!img)return;
 if(url){img.src=url;box.hidden=false;if(rm)rm.checked=false}else{img.removeAttribute('src');box.hidden=true;if(rm)rm.checked=false}}
function renderBlog(){renderSuggestions();
 setMsg('blog-msg','جارٍ التحميل…');
 /* Merge DB posts with repo-seeded posts (data/blog/posts.json): every
    published article must be visible/editable here, DB row wins by slug. */
 Promise.all([
  sb.from('blog_posts').select('*').order('updated_at',{ascending:false}),
  fetch('../data/blog/posts.json',{cache:'no-store'}).then(function(r){return r.ok?r.json():{records:[]}}).catch(function(){return{records:[]}})
 ]).then(function(res){
  var r=res[0],repo=(res[1]&&res[1].records)||[];
  blogRepoSlugs={};repo.forEach(function(p){blogRepoSlugs[p.slug]=true});
  if(r.error){setMsg('blog-msg','تعذر تحميل المقالات: '+r.error.message);return}
  var db=r.data||[],seen={};db.forEach(function(p){seen[p.slug]=true});
  blogPosts=db.concat(repo.filter(function(p){return !seen[p.slug]}).map(function(p){p._repo=true;return p}));
  setMsg('blog-msg',canEdit()?'':'دورك الحالي ('+(myRole||'غير معروف')+') لا يسمح بالتعديل — التعديل للمالك أو المحرر فقط.');
  blogFilterCounts($('blog-status-filter'),blogPosts,function(p){return p.status||'draft'});
  renderBlogList();
 });
}
function renderBlogList(){
  var box=$('blog-list');box.innerHTML='';
  blogFilterCounts($('blog-status-filter'),blogPosts,function(p){return p.status||'draft'});
  var shown=blogPosts.filter(function(p){return (blogStatusFilter==='all'||(p.status||'draft')===blogStatusFilter)&&blogMatches(blogSearch,[p.title,p.excerpt,p.slug,p.body])});
  blogShown=blogSortItems(shown,blogSort,function(p){return p.updated_at||p.published_at||p.created_at});
  blogSummary('blog-summary',blogShown.length,blogPosts.length,'مقال');
  blogBulkBar('blog',blogSel,blogShown);
  if(!blogShown.length){box.innerHTML='<div class="empty"><strong>لا مقالات مطابقة</strong>جرّب تغيير الحالة أو كلمة البحث، أو امسح الفلاتر.</div>';return}
  blogShown.forEach(function(p){
   var st=p.status||'draft';
   var c=el('div','card blog-card'+(blogSel[p.slug]?' sel':''));c.dataset.slug=p.slug;
   var head=el('div','blog-card-head');
   head.appendChild(blogCheck(blogSel,p.slug,'تحديد مقال '+p.title,function(){renderBlogList()}));
   var h=el('h2',null,p.title);head.appendChild(h);
   var pill=el('span','st blog-'+st,blogStatusLabel(p));head.appendChild(pill);c.appendChild(head);
   var meta=el('p','mute');meta.innerHTML=(p._repo?'مقال منشور على الموقع · ':'')+'<span dir="ltr">/blog/'+esc(p.slug)+'/</span>'+(p.updated_at?' · آخر تحديث '+esc(fdate(p.updated_at)):'');c.appendChild(meta);
   var th=blogImageThumb(p.image_url,p.title);if(th)c.appendChild(th);
   if(p.excerpt)c.appendChild(el('p',null,p.excerpt));
   var acts=el('div','blog-actions');
   var ed=el('button','btn sm','تعديل');ed.disabled=!canEdit();ed.title=canEdit()?'تعديل المقال':'التعديل للمالك أو المحرر فقط';ed.onclick=function(){editBlog(p)};
   var pub=el('button','btn sm pri',st==='published'?'إخفاء (إلغاء النشر)':'نشر');pub.disabled=!canEdit();pub.onclick=function(){toggleBlog(p)};
   var del=el('button','btn sm danger','حذف');del.disabled=!canEdit();del.onclick=function(){deleteBlog(p)};
   acts.append(ed,pub,del);c.appendChild(acts);box.appendChild(c);
  });
}
function editBlog(p){blogEditing=p;$('blog-form').hidden=false;$('blog-form-title').textContent=p?'تعديل مقال منشور':'مقال جديد';
 $('blog-id').value=(p&&p.id)?p.id:'';$('blog-title').value=p?p.title:'';$('blog-slug').value=p?p.slug:'';
 $('blog-slug').readOnly=!!p;$('blog-slug').title=p?'رابط المقال ثابت حتى لا ينكسر الرابط المنشور':'';
 $('blog-excerpt').value=p?(p.excerpt||''):'';$('blog-image').value='';blogImagePreview(p?(p.image_url||''): '');$('blog-body').value=p?p.body:'';$('blog-status').value=p?p.status:'draft';var hb=$('blog-hide');if(hb){hb.hidden=!(p&&p.status==='published');hb.onclick=p?function(){toggleBlog(p)}:null}
 blogBodyPreview();$('blog-form').scrollIntoView({behavior:'smooth',block:'start'});$('blog-title').focus()}
function blogSaved(msg){toast(msg);$('blog-form').hidden=true;blogEditing=null;renderBlog();triggerPublish('blog-admin').then(function(ok){toast(ok?'بدأ نشر تحديث المقالات':'سيظهر التحديث في النشر المجدول خلال 5 دقائق',ok?'ok':'bad')})}
function blogUpsert(p,row){/* repo-only post: first save inserts its DB copy, same slug */
 return p.id?sb.from('blog_posts').update(row).eq('id',p.id):sb.from('blog_posts').insert(row)}
function blogSetStatus(p,st){var row={slug:p.slug,title:p.title,excerpt:p.excerpt||'',body:p.body,status:st,published_at:st==='published'?(p.published_at||new Date().toISOString()):p.published_at,updated_at:new Date().toISOString()};if(p.author_name!==undefined)row.author_name=p.author_name;if(p.image_url!==undefined)row.image_url=p.image_url;return blogUpsert(p,row)}
function blogDeleteOne(p){if(!p.id||blogRepoSlugs[p.slug])return blogSetStatus(p,'hidden');return sb.from('blog_posts').delete().eq('id',p.id)}
function blogBulk(action){
 var items=blogPosts.filter(function(p){return blogSel[p.slug]});if(!items.length||!canEdit())return;
 var verb=action==='delete'?'حذف':(action==='published'?'نشر':'إخفاء');
 confirmBox(verb+' '+num(items.length)+' مقال','سيتم '+verb+' المقالات المحددة ('+num(items.length)+')'+(action==='delete'?' من الموقع نهائياً، ومقالات الموقع الأصلية تُخفى حتى لا تعود':'')+'. هل تتابع؟',verb+' الآن').then(function(ok){if(!ok)return;
  var done=0,failed=[];
  (function next(i){if(i>=items.length){Object.keys(blogSel).forEach(function(k){delete blogSel[k]});blogSaved('تم '+verb+' '+num(done)+' مقال'+(failed.length?' — تعذر '+num(failed.length)+': '+failed.join('، '):''));return}
   var p=items[i],q=action==='delete'?blogDeleteOne(p):blogSetStatus(p,action);
   q.then(function(r){if(r&&r.error)failed.push(p.title);else done++;next(i+1)}).catch(function(){failed.push(p.title);next(i+1)});
  })(0);
 });
}
function toggleBlog(p){var st=p.status==='published'?'hidden':'published';blogSetStatus(p,st).then(function(r){if(r.error)toast(r.error.message,'bad');else blogSaved(st==='published'?'تم نشر المقال':'تم إخفاء المقال وإلغاء نشره')})}
function deleteBlog(p){confirmBox('حذف المقال','سيُحذف «'+p.title+'» من الموقع.','حذف').then(function(ok){if(!ok)return;delete blogSel[p.slug];blogDeleteOne(p).then(function(r){if(r.error)toast(r.error.message,'bad');else blogSaved((!p.id||blogRepoSlugs[p.slug])?'تم حذف المقال من الموقع (مخفي)':'تم حذف المقال')})})}


function blogAutoFormatHtml(t,escFn){
 var blocks=String(t||'').split(/\n\s*\n/).map(function(b){return b.trim()}).filter(Boolean);
 function inline(x){return escFn(x).replace(/\*\*([^*]+)\*\*/g,'<strong>$1</strong>')}
 function clean(l){return l.trim().replace(/^#{1,3}\s+/,'')}
 function isList(l){return /^([-*•·]|\d{1,2}[.)\-]|[٠-٩]{1,2}[.)\-])\s+/.test(l.trim())}
 function listText(l){return l.trim().replace(/^([-*•·]|\d{1,2}[.)\-]|[٠-٩]{1,2}[.)\-])\s+/,'')}
 function ordered(l){return /^(\d{1,2}|[٠-٩]{1,2})[.)\-]\s+/.test(l.trim())}
 var out=[];
 blocks.forEach(function(block,bi){
  var lines=block.split('\n').map(function(l){return l.trim()}).filter(Boolean);
  if(lines.every(isList)){var tag=lines.every(ordered)?'ol':'ul';out.push('<'+tag+'>'+lines.map(function(l){return '<li>'+inline(listText(l))+'</li>'}).join('')+'</'+tag+'>');return}
  var run=[],i=0;
  function flush(){if(run.length){out.push('<p>'+inline(run.map(clean).join(' '))+'</p>');run=[]}}
  while(i<lines.length){var l=lines[i];
   if(isList(l)){flush();var grp=[];while(i<lines.length&&isList(lines[i]))grp.push(lines[i++]);
    var tg=grp.every(ordered)?'ol':'ul';out.push('<'+tg+'>'+grp.map(function(x){return '<li>'+inline(listText(x))+'</li>'}).join('')+'</'+tg+'>');continue}
   if(l.indexOf('>')===0){flush();out.push('<blockquote>'+inline(l.replace(/^>\s?/,''))+'</blockquote>');i++;continue}
   run.push(l);i++}
  if(run.length===1){var raw=run[0],l2=clean(raw),plain=l2.replace(/\*\*/g,'');
   var label=l2.match(/^(\*\*)?([^:：]{2,30})(\*\*)?[:：]\s*(.+)$/);
   var nxt=blocks[bi+1]||'';
   var words=plain.split(/\s+/).length;
   var heading=plain.length<=60&&!/[.،؛؟!…]$/.test(plain)&&bi>0&&!label&&((words>=2&&words<=8)||(words===1&&isList((nxt.split('\n')[0]||''))))&&nxt.length>plain.length&&!/^\*\*.+\*\*$/.test(l2);
   if(plain.length>15&&((/^[«"“]/.test(plain)&&/[»"”]$/.test(plain))||plain[0]==='"'))out.push('<blockquote>'+inline(plain)+'</blockquote>');
   else if(/^#{1,3}\s/.test(raw)||heading)out.push('<h2>'+inline(plain)+'</h2>');
   else if(label)out.push('<p><strong>'+inline(label[2].trim())+':</strong> '+inline(label[4])+'</p>');
   else out.push('<p>'+inline(l2)+'</p>')}
  else if(run.length&&run.every(function(x){return /^(\*\*)?[^:：]{2,30}(\*\*)?[:：]\s*.+$/.test(clean(x))})){
   run.forEach(function(x){var m=clean(x).match(/^(\*\*)?([^:：]{2,30})(\*\*)?[:：]\s*(.+)$/);
    out.push('<p><strong>'+inline(m[2].trim())+':</strong> '+inline(m[4])+'</p>')})}
  else flush();
 });
 return out.join('');
}

function suggestionAuthorChoice(x){
 if(typeof x.show_author==='boolean')return x.show_author;
 var m=/\[إظهار اسم الناشر:\s*(نعم|لا)\]/.exec(x.body||'');
 return m?m[1]==='نعم':false; /* fail closed: no explicit yes, no name */
}
function suggestionCleanBody(x){
 return (x.body||'').replace(/\n*\[إظهار اسم الناشر:\s*(نعم|لا)\]\s*$/,'').trim();
}
function suggestionExcerpt(body){
 var first=(body.split(/\n\s*\n/).filter(function(b){return b.trim()&&b.trim().indexOf('#')!==0})[0]||'')
  .replace(/^#+\s*/gm,'').replace(/\*\*/g,'').replace(/\s+/g,' ').trim();
 return first.length>160?first.slice(0,157).trim()+'…':first;
}
function renderSuggestions(){
 sb.from('blog_suggestions').select('*').order('created_at',{ascending:false}).then(function(r){
  var box=$('blog-suggestions');if(!box)return;box.innerHTML='';
  if(r.error){box.innerHTML='<div class="empty">تعذر تحميل الاقتراحات: '+esc(r.error.message)+'</div>';return}
  blogSuggestions=r.data||[];
  blogFilterCounts($('suggestion-status-filter'),blogSuggestions,function(x){return (x.status==='new'||x.status==='pending')?'pending':x.status});
  renderSuggestionList();
 });
}
function suggestionStatus(x){return (x.status==='new'||x.status==='pending')?'pending':x.status}
function suggestionDeleteOne(x){return sb.from('blog_suggestions').delete().eq('id',x.id)}
function deleteSuggestion(x){confirmBox('حذف الاقتراح','سيُحذف اقتراح «'+x.title+'» نهائياً من قائمة الاقتراحات.','حذف').then(function(ok){if(!ok)return;delete suggestionSel[x.id];suggestionDeleteOne(x).then(function(r){if(r&&r.error)toast(r.error.message,'bad');else{toast('تم حذف الاقتراح');renderSuggestions()}})})}
function suggestionBulk(action){
 var items=blogSuggestions.filter(function(x){return suggestionSel[x.id]});if(!items.length||!canEdit())return;
 if(action==='reject')items=items.filter(function(x){return suggestionStatus(x)==='pending'});
 if(!items.length){toast('لا اقتراحات جديدة محددة للرفض','bad');return}
 var verb=action==='delete'?'حذف':'رفض';
 confirmBox(verb+' '+num(items.length)+' اقتراح','سيتم '+verb+' الاقتراحات المحددة ('+num(items.length)+')'+(action==='delete'?' نهائياً':'')+'. هل تتابع؟',verb+' الآن').then(function(ok){if(!ok)return;
  var done=0,failed=[];
  (function next(i){if(i>=items.length){Object.keys(suggestionSel).forEach(function(k){delete suggestionSel[k]});toast('تم '+verb+' '+num(done)+' اقتراح'+(failed.length?' — تعذر '+num(failed.length):''),failed.length?'bad':'ok');renderSuggestions();return}
   var x=items[i],q=action==='delete'?suggestionDeleteOne(x):sb.from('blog_suggestions').update({status:'rejected'}).eq('id',x.id);
   q.then(function(r){if(r&&r.error)failed.push(x.title);else done++;next(i+1)}).catch(function(){failed.push(x.title);next(i+1)});
  })(0);
 });
}
function renderSuggestionList(){
  var box=$('blog-suggestions');if(!box)return;box.innerHTML='';
  blogFilterCounts($('suggestion-status-filter'),blogSuggestions,suggestionStatus);
  var shown=blogSuggestions.filter(function(x){return (suggestionStatusFilter==='all'||suggestionStatus(x)===suggestionStatusFilter)&&blogMatches(suggestionSearch,[x.title,x.name,x.area,x.phone,x.body])});
  suggestionShown=blogSortItems(shown,suggestionSort,function(x){return x.created_at});
  blogSummary('suggestion-summary',suggestionShown.length,blogSuggestions.length,'اقتراح');
  blogBulkBar('suggestion',suggestionSel,suggestionShown);
  if(!suggestionShown.length){box.innerHTML='<div class="empty"><strong>لا اقتراحات مطابقة</strong>جرّب تغيير الحالة أو كلمة البحث، أو امسح الفلاتر.</div>';return}
  suggestionShown.forEach(function(x){
   var show=suggestionAuthorChoice(x),clean=suggestionCleanBody(x),st=suggestionStatus(x);
   var c=el('div','card blog-card'+(suggestionSel[x.id]?' sel':''));c.dataset.id=x.id;
   var head=el('div','blog-card-head');
   head.appendChild(blogCheck(suggestionSel,x.id,'تحديد اقتراح '+x.title,function(){renderSuggestionList()}));
   head.appendChild(el('h3',null,x.title));
   head.appendChild(el('span','st sug-'+st,st==='approved'?'تم النشر (معتمد)':(st==='rejected'?'مرفوض':'جديد — بانتظار المراجعة')));
   c.appendChild(head);
   var meta=el('p','mute');meta.innerHTML=esc(x.name)+' · <span dir="ltr">'+esc(x.phone)+'</span> · '+esc(x.area)+(x.created_at?' · '+esc(fdate(x.created_at)):'')+' · إظهار اسم الناشر: <strong>'+(show?'نعم':'لا')+'</strong>';c.appendChild(meta);
   var bodyBox=el('div','prose');bodyBox.innerHTML=blogAutoFormatHtml(clean,esc);var sth=blogImageThumb(x.image_url,x.title);if(sth)c.appendChild(sth);c.appendChild(bodyBox);
   var acts=el('div','blog-actions');
   var ap=el('button','btn sm pri','اعتماد ونشر');ap.disabled=!canEdit()||st!=='pending';
   ap.onclick=function(){
    var slug='post-'+Date.now().toString(36);
    var body=clean+'\n\n**المنطقة:** '+x.area+(show?'\n\n**بقلم:** '+x.name:'');
    var row={slug:slug,title:x.title,excerpt:suggestionExcerpt(clean),body:body,status:'published',published_at:new Date().toISOString()};
    var withAuthor=Object.assign({author_name:show?x.name:null},row);
    sb.from('blog_posts').insert(withAuthor).then(function(r2){
     if(r2.error){
      var plain=Object.assign({},row);
      sb.from('blog_posts').insert(plain).then(function(r3){
       if(r3.error){toast(r3.error.message,'bad');return}
       sb.from('blog_suggestions').update({status:'approved'}).eq('id',x.id)
        .then(function(){blogSaved('تم اعتماد الاقتراح ونشره بتنسيقه')})});
      return}
     sb.from('blog_suggestions').update({status:'approved'}).eq('id',x.id)
      .then(function(){blogSaved('تم اعتماد الاقتراح ونشره بتنسيقه')})});
   };
   var rj=el('button','btn sm','رفض');rj.disabled=!canEdit()||st!=='pending';
   rj.onclick=function(){sb.from('blog_suggestions').update({status:'rejected'}).eq('id',x.id).then(function(r){if(r&&r.error)toast(r.error.message,'bad');else{renderSuggestions();toast('تم رفض الاقتراح')}})};
   var del=el('button','btn sm danger','حذف');del.disabled=!canEdit();del.onclick=function(){deleteSuggestion(x)};
   acts.append(ap,rj,del);c.appendChild(acts);box.appendChild(c);
  });
}

function blogWire(prefix,get,set,render,sel,getShown,bulk){
 var f=$(prefix+'-status-filter');if(f)f.addEventListener('change',function(){set('status',f.value);render()});
 var q=$(prefix+'-search');if(q)q.addEventListener('input',function(){set('search',q.value);render()});
 var s=$(prefix+'-sort');if(s)s.addEventListener('change',function(){set('sort',s.value);render()});
 var cl=$(prefix+'-clear');if(cl)cl.addEventListener('click',function(){set('status','all');set('search','');set('sort','new');if(f)f.value='all';if(q)q.value='';if(s)s.value='new';render();if(q)q.focus()});
 var all=$(prefix+'-select-all');if(all)all.addEventListener('click',function(){var shown=getShown(),allSel=shown.length&&shown.every(function(x){return sel[x.slug||x.id]});shown.forEach(function(x){if(allSel)delete sel[x.slug||x.id];else sel[x.slug||x.id]=true});render()});
 var cs=$(prefix+'-clear-sel');if(cs)cs.addEventListener('click',function(){Object.keys(sel).forEach(function(k){delete sel[k]});render()});
 ['publish','hide','delete','reject'].forEach(function(a){var b=$(prefix+'-'+a+'-sel');if(b)b.addEventListener('click',function(){bulk(a==='publish'?'published':(a==='hide'?'hidden':a))})});
}
var blogBodyEl=$('blog-body'),blogPrevEl=$('blog-body-preview');
function blogBodyPreview(){if(blogPrevEl&&blogBodyEl)blogPrevEl.innerHTML=blogAutoFormatHtml(blogBodyEl.value,esc)}
if(blogBodyEl)blogBodyEl.addEventListener('input',blogBodyPreview);
$('blog-new').addEventListener('click',function(){if(!canEdit()){toast('ليست لديك صلاحية إنشاء مقال','bad');return}editBlog(null)});
$('blog-cancel').addEventListener('click',function(){$('blog-form').hidden=true;blogEditing=null});
$('blog-image').addEventListener('change',function(){var f=this.files&&this.files[0];if(!f){blogImagePreview(blogEditing?(blogEditing.image_url||''): '');return}
 var err=blogImageError(f);if(err){toast(err,'bad');this.value='';return}
 blogImagePreview(URL.createObjectURL(f))});
$('blog-form').addEventListener('submit',function(ev){ev.preventDefault();if(!canEdit()){toast('ليست لديك صلاحية التعديل','bad');return}
 var row={title:$('blog-title').value.trim(),slug:$('blog-slug').value.trim(),excerpt:$('blog-excerpt').value.trim(),body:$('blog-body').value.trim(),status:$('blog-status').value,updated_at:new Date().toISOString()};
 row.published_at=row.status==='published'?((blogEditing&&blogEditing.published_at)||new Date().toISOString()):(blogEditing?blogEditing.published_at:null);
 if(blogEditing&&blogEditing.author_name!==undefined)row.author_name=blogEditing.author_name;
 var file=$('blog-image').files&&$('blog-image').files[0];
 var err=blogImageError(file);if(err){toast(err,'bad');return}
 var save=function(){
  var id=$('blog-id').value;var q=id?sb.from('blog_posts').update(row).eq('id',id):sb.from('blog_posts').insert(row);
  q.then(function(r){if(r.error)toast('تعذر الحفظ: '+r.error.message,'bad');else blogSaved(row.status==='published'?'تم حفظ المقال — ظاهر للزوار':'تم حفظ المقال — غير ظاهر للزوار')});
 };
 if(file){toast('جارٍ رفع الصورة…');blogUploadImage(file,row.slug).then(function(url){row.image_url=url;save()}).catch(function(e){toast(e.message,'bad')})}
 else if($('blog-image-remove').checked){row.image_url=null;save()}
 else if(blogEditing&&blogEditing.image_url!==undefined){row.image_url=blogEditing.image_url;save()}
 else save();
});
blogWire('blog',null,function(k,v){if(k==='status')blogStatusFilter=v;else if(k==='search')blogSearch=v;else blogSort=v},renderBlogList,blogSel,function(){return blogShown},blogBulk);
blogWire('suggestion',null,function(k,v){if(k==='status')suggestionStatusFilter=v;else if(k==='search')suggestionSearch=v;else suggestionSort=v},renderSuggestionList,suggestionSel,function(){return suggestionShown},suggestionBulk);
init();
})();
