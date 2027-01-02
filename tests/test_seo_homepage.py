import json,re,pathlib
root=pathlib.Path(__file__).resolve().parents[1]
html=(root/'index.html').read_text(); gen=(root/'scripts/build_site.py').read_text()
for s in (html,gen):
    assert 'hreflang="ar-eg"' in s and 'geo.region' in s and 'SearchAction' in s
    assert 'موثقة المصادر' not in s
ld=json.loads(re.search(r'application/ld\+json">(.*?)</script>',html).group(1))
assert ld['url']=='https://www.daleelelmahalla.com/' and ld['inLanguage']=='ar-EG'
print('ok')
