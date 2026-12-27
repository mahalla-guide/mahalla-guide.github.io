import pathlib
s=pathlib.Path('admin/business-export.mjs').read_text()
assert "call('preview'" not in s and "call('download'" not in s, "edge must not relay 7MB snapshot"
assert "call('access')" in s
assert "/data/businesses/records.json" in s
assert "AbortSignal.timeout(60000)" in s
assert "20261228-1" in pathlib.Path('admin/index.html').read_text()
assert "business-export.mjs?v=20261228-1" in pathlib.Path('admin/admin.js').read_text()
print("ok")
