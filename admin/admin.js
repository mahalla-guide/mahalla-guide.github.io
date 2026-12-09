(function(){'use strict';
var STATUSES=['جديد','قيد المراجعة','يحتاج استكمال','مرفوض','معتمد للنشر','تم النشر'];
var SKIP_KEYS=['رقم الطلب','نوع الطلب','الصفحة','وقت الإرسال','أقر بأن البيانات صحيحة، وأعلم أنها لا تُنشر قبل مراجعتها واعتمادها'];
var sb=null,rows=[],current=null,filter=-1,query='';
var $=function(id){return document.getElementById(id)};
var dfmt;
try{dfmt=new Intl.DateTimeFormat('ar-EG-u-nu-latn',{dateStyle:'medium',timeStyle:'short'})}catch(e){dfmt=null}
function fdate(s){if(!s)return '—';try{return dfmt?dfmt.format(new Date(s)):s}catch(e){return s}}
function esc(s){var d=document.createElement('div');d.textContent=s==null?'':String(s);return d.innerHTML}
function show(v){['login','list','detail'].forEach(function(x){$('view-'+x).hidden=(x!==v)});
  $('btn-logout').hidden=(v==='login');
  if(v==='list')loadList();}
function setMsg(id,t,ok){var e=$(id);e.textContent=t||'';e.className='msg'+(t?(ok?' ok':' bad'):'');}

function init(){
  fetch('config.json').then(function(r){return r.json()}).then(function(cfg){
    if(!cfg.supabase_url||!cfg.supabase_anon_key){setMsg('login-msg','إعدادات الاتصال غير مكتملة.');return}
    sb=window.supabase.createClient(cfg.supabase_url,cfg.supabase_anon_key);
    sb.auth.onAuthStateChange(function(ev){if(ev==='SIGNED_OUT'){show('login')}});
    return sb.auth.getSession().then(function(r){
      if(r.data&&r.data.session){show('list')}else{show('login')}
    });
  }).catch(function(){setMsg('login-msg','تعذر تحميل الإعدادات. تحقق من الاتصال.')});
}

$('form-login').addEventListener('submit',function(ev){
  ev.preventDefault();
  var email=$('login-email').value.trim(),pass=$('login-pass').value;
  if(!email||!pass){setMsg('login-msg','أدخل البريد وكلمة المرور.');return}
  var b=$('btn-login');b.disabled=true;b.textContent='جارٍ الدخول…';setMsg('login-msg','');
  sb.auth.signInWithPassword({email:email,password:pass}).then(function(r){
    b.disabled=false;b.textContent='دخول';
    if(r.error){setMsg('login-msg','بيانات الدخول غير صحيحة.');return}
    $('login-pass').value='';show('list');
  }).catch(function(){b.disabled=false;b.textContent='دخول';setMsg('login-msg','تعذر الاتصال. حاول مرة أخرى.')});
});

$('btn-logout').addEventListener('click',function(){if(sb)sb.auth.signOut()});
$('btn-refresh').addEventListener('click',loadList);
$('btn-back').addEventListener('click',function(){show('list')});
$('search').addEventListener('input',function(){query=this.value.trim();renderRows()});

function loadList(){
  setMsg('list-msg','جارٍ التحميل…',true);
  sb.from('requests').select('id,request_no,business_name,status,source,payload,reviewer_note,created_at,reviewed_at')
    .order('created_at',{ascending:false}).limit(500)
    .then(function(r){
      if(r.error){setMsg('list-msg','تعذر تحميل الطلبات. قد تكون الجلسة انتهت؛ سجّل الخروج ثم ادخل من جديد.');return}
      rows=r.data||[];setMsg('list-msg','');
      renderChips();renderRows();
    }).catch(function(){setMsg('list-msg','تعذر الاتصال بقاعدة البيانات.')});
}

function renderChips(){
  var c=$('chips');c.innerHTML='';
  var names=['الكل'].concat(STATUSES);
  names.forEach(function(n,i){
    var idx=i-1;
    var cnt=idx<0?rows.length:rows.filter(function(r){return r.status===STATUSES[idx]}).length;
    var b=document.createElement('button');b.className='btn';b.type='button';
    b.textContent=n+' ('+cnt+')';b.setAttribute('aria-pressed',filter===idx?'true':'false');
    b.addEventListener('click',function(){filter=idx;renderChips();renderRows()});
    c.appendChild(b);
  });
}

function renderRows(){
  var tb=$('rows');tb.innerHTML='';
  var q=query.toLowerCase();
  var list=rows.filter(function(r){
    if(filter>=0&&r.status!==STATUSES[filter])return false;
    if(q&&!(String(r.request_no||'').toLowerCase().includes(q)||String(r.business_name||'').toLowerCase().includes(q)))return false;
    return true;
  });
  $('empty').hidden=list.length>0;
  list.forEach(function(r){
    var tr=document.createElement('tr');
    var si=STATUSES.indexOf(r.status);
    tr.innerHTML='<td class="ltr">'+esc(r.request_no)+'</td><td>'+esc(r.business_name||'—')+
      '</td><td><span class="st s'+(si<0?0:si)+'">'+esc(r.status)+'</span></td><td>'+esc(fdate(r.created_at))+
      '</td><td>'+esc(fdate(r.reviewed_at))+'</td>';
    tr.addEventListener('click',function(){openDetail(r)});
    tb.appendChild(tr);
  });
}

function openDetail(r){
  current=r;
  $('d-title').textContent='طلب '+r.request_no;
  var dl=$('d-fields');dl.innerHTML='';
  function add(k,v,ltr){if(v==null||v==='')return;
    var dt=document.createElement('dt');dt.textContent=k;
    var dd=document.createElement('dd');dd.textContent=v;if(ltr)dd.className='ltr';
    dl.appendChild(dt);dl.appendChild(dd);}
  add('رقم الطلب',r.request_no,true);
  add('الحالة الحالية',r.status);
  add('تاريخ الإرسال',fdate(r.created_at));
  add('آخر مراجعة',fdate(r.reviewed_at));
  add('المصدر',r.source,true);
  var p=r.payload||{};
  Object.keys(p).forEach(function(k){
    if(SKIP_KEYS.indexOf(k)>=0)return;
    var v=p[k];if(v==null||v==='')return;
    var ltr=/^\+?[\d\s\-()]+$/.test(v)||/^https?:\/\//.test(v)||/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(v);
    add(k,v,ltr);
  });
  var sel=$('d-status');sel.innerHTML='';
  STATUSES.forEach(function(s){var o=document.createElement('option');o.value=s;o.textContent=s;if(s===r.status)o.selected=true;sel.appendChild(o)});
  $('d-note').value=r.reviewer_note||'';
  setMsg('d-msg','');
  show('detail');
}

$('btn-save').addEventListener('click',function(){
  if(!current)return;
  var b=$('btn-save');b.disabled=true;b.textContent='جارٍ الحفظ…';setMsg('d-msg','');
  sb.from('requests').update({status:$('d-status').value,reviewer_note:$('d-note').value.trim()||null,reviewed_at:new Date().toISOString()})
    .eq('id',current.id).select()
    .then(function(r){
      b.disabled=false;b.textContent='حفظ';
      if(r.error){setMsg('d-msg','تعذر الحفظ: '+(r.error.message||'خطأ غير معروف'));return}
      if(!r.data||r.data.length===0){setMsg('d-msg','لم يُحفظ التغيير: لا يملك هذا الحساب صلاحية المراجعة.');return}
      var u=r.data[0],i=rows.findIndex(function(x){return x.id===u.id});
      if(i>=0)rows[i]=Object.assign({},rows[i],u);
      current=rows[i]||current;setMsg('d-msg','تم الحفظ.',true);
      openDetail(current);setMsg('d-msg','تم الحفظ.',true);
    }).catch(function(){b.disabled=false;b.textContent='حفظ';setMsg('d-msg','تعذر الاتصال. حاول مرة أخرى.')});
});

init();
})();
