import pathlib
s=pathlib.Path('admin/business-export.mjs').read_text()
assert "call('preview'" not in s and "call('download'" not in s, "edge must not relay 7MB snapshot"
assert "call('access')" in s
assert "/data/businesses/records.json" in s
assert "AbortSignal.timeout(60000)" in s
assert "20261228-1" in pathlib.Path('admin/index.html').read_text()
assert "business-export.mjs?v=20261228-1" in pathlib.Path('admin/admin.js').read_text()
print("ok")

fn=pathlib.Path('supabase/functions/business-export/index.ts').read_text()
assert 'rest/v1/admin_users' in fn, "roles table is public.admin_users (migration 008)"
assert 'profiles' not in fn, "no profiles table exists; deployed copy querying it must be redeployed"
assert 'rest/v1/businesses' not in fn and 'from("businesses")' not in fn, "no businesses table; data is static snapshot"
assert 'records.json' not in fn, "snapshot fetched client-side (PR #34)"
assert '"access"' in fn and '"preview"' not in fn and '"download"' not in fn
