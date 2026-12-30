import pathlib, glob
root=pathlib.Path(__file__).resolve().parents[1]
src=(root/'scripts/build_pages.py').read_text()
assert '("الإحداثيات",' not in src
assert 'sources_html(v.get' not in src
for f in glob.glob(str(root/'village/*/index.html')):
    t=pathlib.Path(f).read_text()
    assert '<td>الإحداثيات</td>' not in t, f
    assert '<td>المصادر</td>' not in t, f
    assert 'alamiria.com' not in t, f
print('ok')
