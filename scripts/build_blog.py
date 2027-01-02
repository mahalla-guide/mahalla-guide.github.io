# -*- coding: utf-8 -*-
"""Sync published blog posts from Supabase (if configured) and build /blog/ static pages.
If table is not applied yet or fetch fails, keep repo data/blog/posts.json so directory builds never break."""
import html, json, os, re, shutil, urllib.parse, urllib.request
from datetime import datetime, timezone
try:
 from zoneinfo import ZoneInfo
 CAIRO=ZoneInfo("Africa/Cairo")
except Exception:
 from datetime import timedelta
 CAIRO=timezone(timedelta(hours=2))
ROOT=os.environ.get("SITE_ROOT",os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BASE="https://www.daleelelmahalla.com"; e=html.escape

# SEO 2027-01-02 (item 2): these two articles must not compete with the
# homepage for the brand query, so their titles lead with the topic and carry
# the brand once at the end. Supabase is the source of truth and sync()
# overwrites data/blog/posts.json from it, so the approved titles are pinned
# here in the generator (applied in _save and build) and survive every
# rebuild even while the DB rows still hold the old titles. To retitle either
# article in admin later, remove its entry here in the same change.
TITLE_OVERRIDES={
 "daleel-el-mahalla-city-and-villages":"مدينتك وقراها في مكان واحد — كيف تستخدم دليل المحلة الكبرى",
 "daleel-el-mahalla-shops-clinics-restaurants":"أرقام وعناوين المحلات والمطاعم والعيادات — كيف تجدها في دليل المحلة الكبرى",
}
def apply_title_overrides(posts):
 for p in posts:
  if p.get("slug") in TITLE_OVERRIDES: p["title"]=TITLE_OVERRIDES[p["slug"]]
 return posts
def link_home_in_body(p):
 """Link the first «دليل المحلة الكبرى» mention in the two pinned articles
 to the homepage (anchor text unchanged, no wording added or removed).
 Both bodies mention it within the first 100 words; idempotent."""
 body=p.get("body") or ""
 if p.get("slug") not in TITLE_OVERRIDES or "[دليل المحلة الكبرى](" in body: return body
 return body.replace("دليل المحلة الكبرى","[دليل المحلة الكبرى]("+BASE+"/)",1)
def load_local():
 p=os.path.join(ROOT,"data/blog/posts.json")
 return json.load(open(p,encoding="utf-8")).get("records",[]) if os.path.exists(p) else []
def _fetch(url,key):
 # image_url arrives with migration 023; if it is not applied yet the
 # select fails, so retry without it instead of losing the whole sync
 # (a failed sync must never resurrect draft/hidden repo copies).
 for cols in ("slug,title,excerpt,body,status,published_at,updated_at,image_url",
              "slug,title,excerpt,body,status,published_at,updated_at"):
  req=urllib.request.Request(url+"/rest/v1/blog_posts?select="+cols+"&order=published_at.desc",
   headers={"apikey":key})
  if not key.startswith("sb_secret_"): req.add_header("Authorization","Bearer "+key)
  try:
   with urllib.request.urlopen(req,timeout=20) as r: return json.load(r)
  except Exception:
   if cols.endswith("image_url"): continue
   raise
def _save(merged):
 apply_title_overrides(merged)
 merged.sort(key=lambda p:str(p.get("published_at") or ""),reverse=True)
 os.makedirs(os.path.join(ROOT,"data/blog"),exist_ok=True)
 json.dump({"records":merged},open(os.path.join(ROOT,"data/blog/posts.json"),"w",encoding="utf-8"),ensure_ascii=False,indent=2)
 return merged
def sync():
 url=os.environ.get("SUPABASE_URL","").rstrip("/"); key=os.environ.get("SUPABASE_SERVICE_ROLE_KEY","")
 if url and key:
  try:
   rows=_fetch(url,key)
   # Merge: a DB row wins by slug whatever its status, so editing/hiding a
   # repo-seeded article in admin (which inserts its DB copy) takes effect and
   # a hidden/draft DB copy suppresses the repo copy. Only published posts are
   # written back, so drafts never leak into the public posts.json.
   seen={p.get("slug") for p in rows}
   merged=[p for p in rows if p.get("status")=="published"]+[p for p in load_local() if p.get("slug") not in seen and p.get("status","published")=="published"]
   print("blog sync: service key,",len(rows),"rows,",len(merged),"published")
   return _save(merged)
  except Exception as ex:
   # Never silently keep the repo copy: a draft/hidden article would stay
   # public (2026-12-29). Fall through to the anon read below.
   print("blog sync: service key FAILED:",ex)
 # Anon fallback: RLS lets the public anon key read published posts only, so
 # its result is exactly the public set. It is authoritative here: a repo
 # copy absent from it is draft/hidden in admin and must not resurface.
 try:
  cfg=json.load(open(os.path.join(ROOT,"admin/config.json"),encoding="utf-8"))
  rows=[p for p in _fetch(cfg["supabase_url"].rstrip("/"),cfg["supabase_anon_key"]) if p.get("status")=="published"]
  if rows:
   print("blog sync: anon fallback,",len(rows),"published")
   return _save(rows)
  print("blog sync: anon returned no published posts; keeping repo copy")
 except Exception as ex:
  print("blog sync: anon fallback FAILED:",ex)
 return load_local()
def display_date(p):
 # published_at is the approval instant in UTC; show its calendar date in
 # Egypt (Africa/Cairo), so an article approved after midnight local time
 # does not appear dated the previous (UTC) day.
 raw=str(p.get("published_at") or "")
 try:
  dt=datetime.fromisoformat(raw.replace("Z","+00:00"))
 except ValueError:
  return raw[:10]
 if dt.tzinfo is None: return raw[:10]
 return dt.astimezone(CAIRO).date().isoformat()
def inline(s):
 s=e(s)
 s=re.sub(r"\[([^\]]+)\]\((https?://[^)\s]+)\)",r'<a href="\2">\1</a>',s)
 s=re.sub(r"\*\*([^*]+)\*\*",r"<strong>\1</strong>",s)
 s=re.sub(r"(?<!href=\")(?<!>)(https?://[^\s<]+)",r'<a href="\1" dir="ltr">\1</a>',s)
 s=re.sub(r"([\w.+-]+@[\w-]+\.[\w.]+)",r'<a href="mailto:\1" dir="ltr">\1</a>',s)
 return s
def render_body(body):
 # Auto professional formatting (2027-01-01): user writes plain text only;
 # headings/lists/quotes/labels are detected at render, wording unchanged.
 # Existing markdown markers are honoured/stripped, never shown raw.
 out=[]; blocks=[b.strip() for b in re.split(r"\n\s*\n",body or "") if b.strip()]
 def clean(l): return re.sub(r"^#{1,3}\s+","",l.strip())
 def is_list(l): return bool(re.match(r"^([-*•·]|\d{1,2}[.)\-]|[٠-٩]{1,2}[.)\-])\s+",l.strip()))
 def list_text(l): return re.sub(r"^([-*•·]|\d{1,2}[.)\-]|[٠-٩]{1,2}[.)\-])\s+","",l.strip())
 def ordered(l): return bool(re.match(r"^(\d{1,2}|[٠-٩]{1,2})[.)\-]\s+",l.strip()))
 for bi,block in enumerate(blocks):
  lines=[l.strip() for l in block.splitlines() if l.strip()]
  if all(is_list(l) for l in lines):
   tag="ol" if all(ordered(l) for l in lines) else "ul"
   out.append(f"<{tag}>"+"".join(f"<li>{inline(list_text(l))}</li>" for l in lines)+f"</{tag}>"); continue
  # mixed block: split runs of list lines from prose lines
  run=[]
  def flush_run():
   if run: out.append("<p>"+inline(" ".join(clean(x) for x in run))+"</p>"); run.clear()
  i=0
  while i<len(lines):
   l=lines[i]
   if is_list(l):
    flush_run(); grp=[]
    while i<len(lines) and is_list(lines[i]): grp.append(lines[i]); i+=1
    tag="ol" if all(ordered(x) for x in grp) else "ul"
    out.append(f"<{tag}>"+"".join(f"<li>{inline(list_text(x))}</li>" for x in grp)+f"</{tag}>"); continue
   if l.startswith(">"):
    flush_run(); out.append(f"<blockquote>{inline(l.lstrip('> ').strip())}</blockquote>"); i+=1; continue
   run.append(l); i+=1
  if len(run)==1:
   l=clean(run[0]); plain=re.sub(r"\*\*","",l)
   quoted=len(plain)>15 and ((plain[0] in '«"“' and plain[-1] in '»"”') or plain.startswith('"'))
   label=re.match(r"^(\*\*)?([^:：]{2,30})(\*\*)?[:：]\s*(.+)$",l)
   nxt=blocks[bi+1] if bi+1<len(blocks) else ""
   heading=(len(plain)<=60 and not re.search(r"[.،؛؟!…]$",plain) and bi>0
            and not label and (2<=len(plain.split())<=8 or (len(plain.split())==1 and is_list(nxt.splitlines()[0]))) and len(nxt)>len(plain)
            and not re.fullmatch(r"\*\*.+\*\*",l))
   if quoted: out.append(f"<blockquote>{inline(plain)}</blockquote>")
   elif re.match(r"^#{1,3}\s",run[0]) or heading: out.append(f"<h2>{inline(plain)}</h2>")
   elif label: out.append(f"<p><strong>{inline(label.group(2).strip())}:</strong> {inline(label.group(4))}</p>")
   elif re.fullmatch(r"\*\*.+\*\*",l): out.append(f"<p>{inline(l)}</p>")
   else: out.append(f"<p>{inline(l)}</p>")
  elif run and all(re.match(r"^(\*\*)?[^:：]{2,30}(\*\*)?[:：]\s*.+$",clean(x)) for x in run):
   for x in run:
    m=re.match(r"^(\*\*)?([^:：]{2,30})(\*\*)?[:：]\s*(.+)$",clean(x))
    out.append(f"<p><strong>{inline(m.group(2).strip())}:</strong> {inline(m.group(4))}</p>")
  elif run: flush_run()
 return "".join(out)
def valid_image(p):
 """Cover image URL from the DB/repo, https only (never javascript:/data:)."""
 u=str((p or {}).get("image_url") or "").strip()
 if not u or any(c in u for c in ' \t\r\n"\'<>'): return ""
 parts=urllib.parse.urlsplit(u)
 return u if parts.scheme=="https" and parts.netloc else ""
def page(title,desc,depth,path,body,ld=None,image="",noindex=False):
 base="../"*depth
 return f"""<!DOCTYPE html><html lang="ar-EG" dir="rtl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(title)}</title><meta name="description" content="{e(desc)}"><meta name="robots" content="noai,noimageai{",noindex,follow" if noindex else ""}">
<meta property="og:type" content="{'article' if depth==2 else 'website'}"><meta property="og:title" content="{e(title)}"><meta property="og:description" content="{e(desc)}">
<meta property="og:locale" content="ar_EG"><meta property="og:site_name" content="دليل المحلة الكبرى"><meta property="og:image" content="{e(image or BASE+'/assets/images/og-ar.png')}">
<meta name="twitter:card" content="summary_large_image"><meta name="twitter:image" content="{e(image or BASE+'/assets/images/og-ar.png')}">
<link rel="canonical" href="{BASE}/{path}"><meta property="og:url" content="{BASE}/{path}"><link rel="stylesheet" href="{base}assets/css/style.css">
<meta name="theme-color" content="#104638"><link rel="icon" type="image/svg+xml" href="{base}favicon.svg"><link rel="icon" sizes="16x16" type="image/png" href="{base}assets/images/favicon-16.png"><link rel="icon" sizes="32x32" type="image/png" href="{base}assets/images/favicon-32.png"><link rel="alternate icon" href="{base}assets/images/favicon.ico"><link rel="apple-touch-icon" sizes="180x180" href="{base}assets/images/apple-touch-icon.png">
{('<script type="application/ld+json">'+json.dumps(ld,ensure_ascii=False)+'</script>') if ld else ''}</head><body>
<a class="skip" href="#main">تخطَّ إلى المحتوى</a><header class="hdr"><div class="wrap"><a class="logo" href="{base}">دليل المحلة الكبرى</a>
<nav class="nav" aria-label="القائمة الرئيسية">
<a href="{base}">الرئيسية</a><a href="{base}categories/">الأنشطة</a><a href="{base}villages/">القرى</a><a href="{base}add/">أضف نشاطك</a><details class="nav-more"><summary>المزيد</summary><div class="nav-more-menu"><a href="{base}local-units/">الوحدات</a><a href="{base}map/">الخريطة</a><a href="{base}browse/">تصفح وفلترة</a><a href="{base}blog/">المقالات</a><a href="{base}contact/">تواصل معنا</a></div></details>
</nav>
<div class="tools"><button class="btn" data-theme-toggle aria-pressed="false">الوضع الليلي</button></div></div></header>
<main id="main">{body}</main><footer class="ftr"><div class="wrap"><p><a href="{base}about/">عن الدليل</a> · <a href="{base}blog/">المقالات</a> · <a href="{base}contact/">تواصل معنا</a></p><div class="base"><span>© {__import__("datetime").datetime.now().year} دليل المحلة الكبرى</span></div></div></footer>
<script src="{base}assets/js/main.js" defer></script></body></html>"""
def area_options():
 """City + every village as a real <select> choice, grouped by local unit.

 Rendered at build time (no fetch), so the list is there the moment the
 suggest page opens and the visitor only has to pick, never type a name.
 """
 try:
  villages=json.load(open(os.path.join(ROOT,"data/geography/villages.json"),encoding="utf-8"))["records"]
 except Exception:
  villages=[]
 groups={}
 for v in villages:
  name=(v.get("name_ar") or "").strip()
  if name: groups.setdefault((v.get("local_unit") or "قرى أخرى").strip(),[]).append(name)
 out=['<optgroup label="المدينة"><option value="مدينة المحلة الكبرى">مدينة المحلة الكبرى</option></optgroup>']
 for unit in sorted(groups):
  opts="".join(f'<option value="{e(n)}">{e(n)}</option>' for n in sorted(set(groups[unit])))
  out.append(f'<optgroup label="الوحدة المحلية: {e(unit)}">{opts}</optgroup>')
 out.append('<optgroup label="غير مذكورة"><option value="أخرى / عزبة أو منطقة غير مذكورة">أخرى / عزبة أو منطقة غير مذكورة</option></optgroup>')
 return "".join(out)
def share_caption(p,excerpt_limit=180):
 """Ready caption in a few short lines (user request 2026-12-29;
 label line removed 2026-12-30): title, up to two short excerpt lines,
 then the link. Facebook/LinkedIn ignore prefilled text and read the page's
 og:title/og:description instead, so those carry the same «مقال» label."""
 url=f"{BASE}/blog/{p['slug']}/"; title=(p.get("title") or "").strip()
 excerpt=re.sub(r"\*\*([^*]+)\*\*",r"\1",p.get("excerpt") or "")
 excerpt=re.sub(r"\[([^\]]+)\]\([^)]+\)",r"\1",excerpt)
 excerpt=re.sub(r"\s+"," ",excerpt).strip()
 lines=[]
 for sentence in re.split(r"(?<=[.؟!])\s+",excerpt):
  sentence=sentence.strip()
  if not sentence: continue
  if sum(len(x) for x in lines)+len(sentence)>excerpt_limit:
   room=excerpt_limit-sum(len(x) for x in lines)
   if room>30: lines.append(sentence[:room].rsplit(" ",1)[0].rstrip("،,")+"…")
   break
  lines.append(sentence)
  if len(lines)>=2: break
 # One long sentence reads as a wall in a caption; break it at the comma
 # nearest its middle so the excerpt is two short lines.
 if len(lines)==1 and len(lines[0])>75 and "،" in lines[0]:
  s=lines[0]; cuts=[m.start() for m in re.finditer("،",s)]
  cut=min(cuts,key=lambda i:abs(i-len(s)//2))
  lines=[s[:cut+1].strip(),s[cut+1:].strip()]
 caption="\n".join([f"«{title}»"]+lines+["👇 اقرأ المقال كاملاً من هنا:",url])
 return caption
def share_html(p):
 """Social share row at the end of every article (user request 2026-12-29),
 prefilled with share_caption() wherever the platform accepts text."""
 url=f"{BASE}/blog/{p['slug']}/"
 caption=share_caption(p); short=share_caption(p,excerpt_limit=80)
 # Platforms that take url separately get the caption without its link line.
 no_url=lambda c:c.rsplit("\n",1)[0]
 q=lambda s:urllib.parse.quote(s,safe="")
 # Facebook takes the caption in `quote`, LinkedIn in title/summary; both
 # may still drop it in their apps, so clicking either also copies the full
 # caption for pasting. The native share button (Web Share API) is the
 # reliable automatic route on phones: the OS sheet carries text + link
 # into WhatsApp/Facebook/etc. exactly as previewed above.
 links=[("واتساب",f"https://wa.me/?text={q(caption)}",False),("فيسبوك",f"https://www.facebook.com/sharer/sharer.php?u={q(url)}&quote={q(no_url(caption))}",True),("إكس",f"https://twitter.com/intent/tweet?text={q(no_url(short))}&url={q(url)}",False),("تيليجرام",f"https://t.me/share/url?url={q(url)}&text={q(no_url(caption))}",False),("لينكدإن",f"https://www.linkedin.com/sharing/share-offsite/?url={q(url)}&title={q(p.get('title') or '')}&summary={q(no_url(caption))}",True)]
 copy_js=" onclick=\"navigator.clipboard&&navigator.clipboard.writeText(this.dataset.caption)\""
 btns="".join(f'<a class="btn" href="{href}" target="_blank" rel="noopener noreferrer" aria-label="شارك على {name}" data-caption="{e(caption)}"{copy_js if copy else ""}>{name}</a>' for name,href,copy in links)
 native=(f'<button class="btn pri" type="button" data-title="{e(p.get("title") or "")}" data-text="{e(no_url(caption))}" data-url="{e(url)}" data-caption="{e(caption)}" '
  f'onclick="if(navigator.share){{navigator.share({{title:this.dataset.title,text:this.dataset.text,url:this.dataset.url}}).catch(()=>{{}})}}'
  f'else if(navigator.clipboard){{navigator.clipboard.writeText(this.dataset.caption).then(()=>this.textContent=\'تم نسخ الكابشن ✓ الصقه في أي تطبيق\')}}">مشاركة الآن</button>')
 preview="<br>".join(e(line) for line in caption.splitlines())
 return (f'<section aria-label="شارك المقال" style="margin-top:2rem;padding-top:1.25rem;border-top:1px solid #d8e2dc">'
  f'<h2 style="margin:0 0 .75rem">شارك المقال</h2>'
  f'<p style="margin:0 0 .75rem;padding:.75rem 1rem;border:1px solid #d8e2dc;border-radius:.5rem;line-height:1.9">{preview}</p>'
  f'<div style="display:flex;flex-wrap:wrap;gap:.5rem">{native}{btns}'
  f'<button class="btn" type="button" data-caption="{e(caption)}" onclick="navigator.clipboard&&navigator.clipboard.writeText(this.dataset.caption).then(()=>this.textContent=\'تم نسخ الكابشن ✓\')">نسخ الكابشن والرابط</button></div>'
  f'<p style="margin:.6rem 0 0" class="mute">اضغط «مشاركة الآن» ليظهر الكابشن تلقائياً في تطبيقك. فيسبوك ولينكدإن قد لا يعرضان النص الجاهز، فعند الضغط عليهما يُنسخ الكابشن لتلصقه فوق الرابط.</p></section>')

POPULAR_SECTORS=(("food-restaurants","مطاعم المحلة الكبرى"),
 ("health-medical","عيادات وصيدليات المحلة الكبرى"),
 ("trade-shopping","محلات وأرقام المحلة الكبرى"),
 ("industry-factories","مصانع المحلة الكبرى"))
def popular_search_html(depth):
 """«بحث شائع في المحلة الكبرى» sector links (internal linking):
 the four most-searched sectors plus all activities, on /blog/ and
 at the end of every article. Same anchors as /about/ and
 /categories/; article text itself is untouched."""
 base="../"*depth
 lis="".join(f'<li><a href="{base}category/{slug}/">{label}</a></li>'
             for slug,label in POPULAR_SECTORS)
 lis+=f'<li><a href="{base}categories/">كل أنشطة وخدمات المحلة الكبرى وقراها</a></li>'
 return f'<section aria-label="بحث شائع في المحلة الكبرى"><h2>بحث شائع في المحلة الكبرى</h2><ul class="vl">{lis}</ul></section>'
def build():
 posts=apply_title_overrides([dict(p) for p in sync() if p.get("status","published")=="published" and re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*",p.get("slug",""))])
 blog=os.path.join(ROOT,"blog"); os.makedirs(blog,exist_ok=True)
 keep={p["slug"] for p in posts}|{"suggest"}
 for name in os.listdir(blog):
  if os.path.isdir(os.path.join(blog,name)) and name not in keep: shutil.rmtree(os.path.join(blog,name))
 cards="".join(f'<article class="card">{(f'<a href="{p["slug"]}/"><img class="blog-card-img" src="{e(valid_image(p))}" alt="{e(p["title"])}" loading="lazy"></a>' if valid_image(p) else "")}<h2><a href="{p["slug"]}/">{e(p["title"])}</a></h2><p>{e(p.get("excerpt") or "")}</p><p class="mute">{e(display_date(p))}</p></article>' for p in posts) or "<p>لا مقالات منشورة بعد.</p>"
 open(os.path.join(blog,"index.html"),"w",encoding="utf-8").write(page("مقالات دليل المحلة الكبرى","مقالات وأدلة محلية عن المحلة الكبرى والقرى والخدمات والأنشطة.",1,"blog/",
  f'<section class="ph"><div class="wrap"><h1>مقالات دليل المحلة الكبرى</h1><p>أدلة محلية عملية للمدينة والمركز والقرى.</p><p><a class="btn pri" href="suggest/">اقترح مقالاً</a></p></div></section><div class="wrap body">{cards}{popular_search_html(1)}</div>'))
 for p in posts:
  paras=render_body(link_home_in_body(p))
  ld={"@context":"https://schema.org","@type":"Article","headline":p["title"],"description":p.get("excerpt",""),"datePublished":p.get("published_at"),"dateModified":p.get("updated_at") or p.get("published_at"),"inLanguage":"ar-EG","mainEntityOfPage":f'{BASE}/blog/{p["slug"]}/',"publisher":{"@type":"Organization","@id":BASE+"/#organization","name":"دليل المحلة الكبرى","url":BASE+"/"}}
  _am=re.search(r"بقلم:?\**\s*([^\n*]{2,60})",p.get("body") or "")
  ld["author"]=({"@type":"Person","name":_am.group(1).strip()} if _am else
                {"@type":"Organization","@id":BASE+"/#organization","name":"دليل المحلة الكبرى","url":BASE+"/"})
  if valid_image(p): ld["image"]=valid_image(p)
  ld=[ld,{"@context":"https://schema.org","@type":"BreadcrumbList","itemListElement":[
   {"@type":"ListItem","position":1,"name":"الرئيسية","item":BASE+"/"},
   {"@type":"ListItem","position":2,"name":"المقالات","item":BASE+"/blog/"},
   {"@type":"ListItem","position":3,"name":p["title"],"item":f'{BASE}/blog/{p["slug"]}/'}]}]
  d=os.path.join(blog,p["slug"]); os.makedirs(d,exist_ok=True)
  open(os.path.join(d,"index.html"),"w",encoding="utf-8").write(page(p["title"],"مقال من دليل المحلة الكبرى: "+(p.get("excerpt") or p["title"]),2,f'blog/{p["slug"]}/',
   f'<section class="ph"><div class="wrap"><ol class="crumbs"><li><a href="../../">الرئيسية</a></li><li><a href="../">المقالات</a></li><li>{e(p["title"])}</li></ol><h1>{e(p["title"])}</h1><p>{e(p.get("excerpt") or "")}</p><p class="mute">{e(display_date(p))}</p></div></section><article class="wrap body prose">{(f'<figure class="article-hero"><img src="{e(valid_image(p))}" alt="{e(p["title"])}"></figure>' if valid_image(p) else "")}{paras}{share_html(p)}{popular_search_html(2)}</article>',ld,valid_image(p)))
 suggest=open(os.path.join(ROOT,"scripts/blog_suggest.html"),encoding="utf-8").read().replace("<!--AREA_OPTIONS-->",area_options())
 os.makedirs(os.path.join(blog,"suggest"),exist_ok=True)
 open(os.path.join(blog,"suggest","index.html"),"w",encoding="utf-8").write(page("اقترح مقالاً | دليل المحلة الكبرى","اقترح مقالاً محلياً لدليل المحلة الكبرى للمراجعة من الإدارة.",2,"blog/suggest/",suggest,noindex=True))
 print("blog built",len(posts)); return posts
if __name__=="__main__": build()
