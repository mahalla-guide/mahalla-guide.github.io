import glob,re,json,xml.etree.ElementTree as ET
biz=glob.glob('business/*/index.html'); assert len(biz)>2000
titles=[re.search(r'<title>(.*?)</title>',open(p,encoding='utf-8').read(),re.S).group(1) for p in biz]
assert len(set(titles))>=len(titles)-2, (len(titles),len(set(titles)))
metas=[re.search(r'name="description" content="(.*?)"',open(p,encoding='utf-8').read(),re.S).group(1) for p in biz]
assert sum(len(m)>=70 for m in metas)/len(metas)>0.95
assert sum('"geo"' in open(p,encoding='utf-8').read() for p in biz)>2000
assert all('BreadcrumbList' in open(p,encoding='utf-8').read() for p in biz[:50])
ns={'s':'http://www.sitemaps.org/schemas/sitemap/0.9'}; root=ET.parse('sitemap.xml').getroot()
urls=[u.findtext('s:loc',None,ns) for u in root]
assert not any(u.endswith('/browse/') or u.endswith('/favorites/') for u in urls)
assert 'noindex' in open('browse/index.html',encoding='utf-8').read()
assert 'noindex' in open('favorites/index.html',encoding='utf-8').read()
# invariant: every sitemap URL exists locally and is indexable (no noindex meta),
# so Search Console never sees a sitemap page it is told not to index.
for u in urls:
    rel=u.split('daleelelmahalla.com',1)[1].strip('/')
    f=(rel+'/index.html') if rel else 'index.html'
    html=open(f,encoding='utf-8').read()
    assert not re.search(r'<meta name="robots" content="[^"]*noindex',html), u
# no fabricated uniform lastmod: static pages omit it
assert any(u.find('s:lastmod',ns) is None for u in root)
print('seo recovery ok',len(biz),len(urls))
