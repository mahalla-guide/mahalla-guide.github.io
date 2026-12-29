# -*- coding: utf-8 -*-
"""Sync published blog posts from Supabase (if configured) and build /blog/ static pages.
If table is not applied yet or fetch fails, keep repo data/blog/posts.json so directory builds never break."""
import html, json, os, re, shutil, urllib.request
ROOT=os.environ.get("SITE_ROOT",os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BASE="https://www.daleelelmahalla.com"; e=html.escape
def load_local():
 p=os.path.join(ROOT,"data/blog/posts.json")
 return json.load(open(p,encoding="utf-8")).get("records",[]) if os.path.exists(p) else []
def sync():
 url=os.environ.get("SUPABASE_URL","").rstrip("/"); key=os.environ.get("SUPABASE_SERVICE_ROLE_KEY","")
 if not url or not key: return load_local()
 try:
  req=urllib.request.Request(url+"/rest/v1/blog_posts?select=slug,title,excerpt,body,status,published_at,updated_at&status=eq.published&order=published_at.desc",
   headers={"apikey":key})
  if not key.startswith("sb_secret_"): req.add_header("Authorization","Bearer "+key)
  with urllib.request.urlopen(req,timeout=20) as r: rows=json.load(r)
  os.makedirs(os.path.join(ROOT,"data/blog"),exist_ok=True)
  json.dump({"records":rows},open(os.path.join(ROOT,"data/blog/posts.json"),"w",encoding="utf-8"),ensure_ascii=False,indent=2)
  return rows
 except Exception as ex:
  print("blog sync skipped:",ex); return load_local()
def page(title,desc,depth,path,body,ld=None):
 base="../"*depth
 return f"""<!DOCTYPE html><html lang="ar" dir="rtl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(title)}</title><meta name="description" content="{e(desc)}"><meta name="robots" content="noai,noimageai">
<meta property="og:type" content="{'article' if depth==2 else 'website'}"><meta property="og:title" content="{e(title)}"><meta property="og:description" content="{e(desc)}">
<meta property="og:locale" content="ar_EG"><meta property="og:site_name" content="دليل المحلة الكبرى"><meta property="og:image" content="{BASE}/assets/images/og-ar.png">
<link rel="canonical" href="{BASE}/{path}"><meta property="og:url" content="{BASE}/{path}"><link rel="stylesheet" href="{base}assets/css/style.css">
{('<script type="application/ld+json">'+json.dumps(ld,ensure_ascii=False)+'</script>') if ld else ''}</head><body>
<a class="skip" href="#main">تخطَّ إلى المحتوى</a><header class="hdr"><div class="wrap"><a class="logo" href="{base}">دليل المحلة الكبرى</a>
<nav class="nav"><a href="{base}">الرئيسية</a><a href="{base}categories/">الأنشطة</a><a href="{base}villages/">القرى</a><a href="{base}blog/">المقالات</a><a href="{base}add/">أضف نشاطك</a><a href="{base}contact/">تواصل معنا</a></nav>
<div class="tools"><button class="btn" data-theme-toggle aria-pressed="false">الوضع الليلي</button></div></div></header>
<main id="main">{body}</main><footer class="ftr"><div class="wrap"><p><a href="{base}blog/">المقالات</a> · <a href="{base}contact/">تواصل معنا</a></p><div class="base"><span>© 2026 دليل المحلة الكبرى</span></div></div></footer>
<script src="{base}assets/js/main.js" defer></script></body></html>"""
def build():
 posts=[p for p in sync() if p.get("status","published")=="published" and re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*",p.get("slug",""))]
 blog=os.path.join(ROOT,"blog"); os.makedirs(blog,exist_ok=True)
 keep={p["slug"] for p in posts}|{"suggest"}
 for name in os.listdir(blog):
  if os.path.isdir(os.path.join(blog,name)) and name not in keep: shutil.rmtree(os.path.join(blog,name))
 cards="".join(f'<article class="card"><h2><a href="{p["slug"]}/">{e(p["title"])}</a></h2><p>{e(p.get("excerpt") or "")}</p><p class="mute">{e(str(p.get("published_at") or "")[:10])}</p></article>' for p in posts) or "<p>لا مقالات منشورة بعد.</p>"
 open(os.path.join(blog,"index.html"),"w",encoding="utf-8").write(page("مقالات دليل المحلة الكبرى","مقالات وأدلة محلية عن المحلة الكبرى والقرى والخدمات والأنشطة.",1,"blog/",
  f'<section class="ph"><div class="wrap"><h1>مقالات دليل المحلة الكبرى</h1><p>أدلة محلية عملية للمدينة والمركز والقرى.</p><p><a class="btn pri" href="suggest/">اقترح مقالاً</a></p></div></section><div class="wrap body">{cards}</div>'))
 for p in posts:
  paras="".join(f"<p>{e(x)}</p>" for x in re.split(r"\n\s*\n",p.get("body","")) if x.strip())
  ld={"@context":"https://schema.org","@type":"Article","headline":p["title"],"description":p.get("excerpt",""),"datePublished":p.get("published_at"),"dateModified":p.get("updated_at") or p.get("published_at"),"inLanguage":"ar-EG","publisher":{"@type":"Organization","name":"دليل المحلة الكبرى"}}
  d=os.path.join(blog,p["slug"]); os.makedirs(d,exist_ok=True)
  open(os.path.join(d,"index.html"),"w",encoding="utf-8").write(page(p["title"]+" | دليل المحلة الكبرى",p.get("excerpt") or p["title"],2,f'blog/{p["slug"]}/',
   f'<section class="ph"><div class="wrap"><ol class="crumbs"><li><a href="../../">الرئيسية</a></li><li><a href="../">المقالات</a></li><li>{e(p["title"])}</li></ol><h1>{e(p["title"])}</h1><p class="mute">{e(str(p.get("published_at") or "")[:10])}</p></div></section><article class="wrap body prose">{paras}<p><a href="../../categories/">تصفح أنشطة وخدمات المحلة الكبرى</a></p></article>',ld))
 suggest=open(os.path.join(ROOT,"scripts/blog_suggest.html"),encoding="utf-8").read()
 os.makedirs(os.path.join(blog,"suggest"),exist_ok=True)
 open(os.path.join(blog,"suggest","index.html"),"w",encoding="utf-8").write(page("اقترح مقالاً | دليل المحلة الكبرى","اقترح مقالاً محلياً لدليل المحلة الكبرى للمراجعة من الإدارة.",2,"blog/suggest/",suggest))
 print("blog built",len(posts)); return posts
if __name__=="__main__": build()
