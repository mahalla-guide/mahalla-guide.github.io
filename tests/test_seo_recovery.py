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
assert not any(u.endswith('/browse/') for u in urls)
assert not any('/category/agriculture-livestock/' in u or '/category/textiles-fabrics/' in u for u in urls)
for slug in ('agriculture-livestock','textiles-fabrics'):
    assert 'noindex' in open(f'category/{slug}/index.html',encoding='utf-8').read()
assert 'noindex' in open('browse/index.html',encoding='utf-8').read()
# no fabricated uniform lastmod: static pages omit it
assert any(u.find('s:lastmod',ns) is None for u in root)
print('seo recovery ok',len(biz),len(urls))
