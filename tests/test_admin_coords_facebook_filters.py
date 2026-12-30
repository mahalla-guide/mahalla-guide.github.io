import pathlib
ROOT = pathlib.Path(__file__).resolve().parents[1]
admin = (ROOT / "admin/admin.js").read_text(encoding="utf-8")
index = (ROOT / "admin/index.html").read_text(encoding="utf-8")
# coordinates filter, same shape as the phone filter (الكل/له/بدون + counts)
assert 'id="b-coords"' in index and 'له إحداثيات' in index and 'بدون إحداثيات' in index
assert "coords:''" in admin and "function bizHasCoords(r)" in admin
assert "B.coords==='has'" in admin and "B.coords==='none'" in admin
assert "nCoords" in admin and "بدون إحداثيات ('+num(all.length-nCoords)+')" in admin
# facebook filter
assert 'id="b-facebook"' in index and 'له فيسبوك' in index and 'بدون فيسبوك' in index
assert "facebook:''" in admin and "function bizHasFacebook(r)" in admin
assert "B.facebook==='has'" in admin and "B.facebook==='none'" in admin
assert "nFb" in admin and "بدون فيسبوك ('+num(all.length-nFb)+')" in admin
# admin edits win field by field, including clearing facebook/coordinates
assert "function bizField(r,section,key)" in admin
assert "hasOwnProperty.call(f,key)" in admin
# coordinates survive إيقاف/تفعيل so inactive rows filter truthfully
assert "coordinates:loc.coordinates||null" in admin
assert "coordinates:loc.coordinates!=null?loc.coordinates" in admin
# listeners wired and cache busted
assert "'cat','area','ver','act','phone','coords','facebook','sort'" in admin
assert "admin.js?v=20261230-5" in index and "admin.css?v=20261230-5" in index
print("admin coordinates/facebook filter tests passed")
