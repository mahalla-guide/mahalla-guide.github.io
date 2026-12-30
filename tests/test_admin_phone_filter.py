import pathlib
ROOT = pathlib.Path(__file__).resolve().parents[1]
admin = (ROOT / "admin/admin.js").read_text(encoding="utf-8")
index = (ROOT / "admin/index.html").read_text(encoding="utf-8")
assert 'id="b-phone"' in index and 'له هاتف' in index and 'بدون هاتف' in index
assert "phone:''" in admin and "function bizHasPhone(r)" in admin
assert "B.phone==='has'" in admin and "B.phone==='none'" in admin
assert "'cat','area','ver','act','phone','coords','facebook','sort'" in admin
assert "admin.js?v=20261230-5" in index and "admin.css?v=20261230-5" in index
print("admin phone filter tests passed")
