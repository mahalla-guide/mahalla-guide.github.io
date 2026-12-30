import pathlib
s=pathlib.Path('admin/business-export.mjs').read_text()
assert "call('preview'" not in s and "call('download'" not in s, "edge must not relay 7MB snapshot"
assert "call('access')" in s
assert "/data/businesses/records.json" in s
assert "AbortSignal.timeout(60000)" in s
assert "20261230-8" in pathlib.Path('admin/index.html').read_text()
assert "business-export.mjs?v=20261230-8" in pathlib.Path('admin/admin.js').read_text()
print("ok")

fn=pathlib.Path('supabase/functions/business-export/index.ts').read_text()
assert 'rest/v1/admin_users' in fn, "roles table is public.admin_users (migration 008)"
assert 'profiles' not in fn, "no profiles table exists; deployed copy querying it must be redeployed"
assert 'rest/v1/businesses' not in fn and 'from("businesses")' not in fn, "no businesses table; data is static snapshot"
assert 'records.json' not in fn, "snapshot fetched client-side (PR #34)"
assert '"access"' in fn and '"preview"' not in fn and '"download"' not in fn

# Regression: route() must not hide the button based on an async access
# probe resolving after businesses load; visibility is role-only, while
# preview/download still call access server-side.
route = s[s.index('function route(isBusiness)'):s.index('button.addEventListener')]
assert "call('access')" not in route, "access probe in route hides export button after load"
assert "button.hidden=!(canExport&&canExport())" in route

# Filtered export must respect EVERY list filter, status included, and use
# the admin list (inactive rows are absent from public records.json).
admin_js = pathlib.Path('admin/admin.js').read_text()
for key in ('act:B.act', 'phone:B.phone', 'coords:B.coords', 'facebook:B.facebook'):
    assert key in admin_js, key
assert 'records:function(scope){return bizExportRecords(scope)}' in admin_js
assert 'function bizFiltered(all)' in admin_js and 'var l=bizFiltered(all);' in admin_js
assert "scope==='filtered'?bizFiltered(all):all" in admin_js
for key in ('f.act', 'f.phone', 'f.coords', 'f.facebook'):
    assert key in s, key
assert "scope.value=Object.values(f).some" in s, "open dialog defaults to filtered when filters set"

# Regression: bizFiltered body must filter, not recurse into itself
_body = admin_js[admin_js.index('function bizFiltered(all){'):admin_js.index('function bizExportRecord')]
assert 'var l=bizFiltered(all)' not in _body, "bizFiltered recurses into itself (export/list stack overflow)"
assert 'all.filter(function(r){' in _body

# Regression: snapshot() must not declare `const records` — it shadows the
# mount() records callback for the whole scope, so `if(records)` throws a
# TDZ ReferenceError and every export preview fails (2026-12-30).
assert 'const records=' not in s, "const records shadows mount records callback (TDZ)"
assert 'const selected=params.scope' in s
