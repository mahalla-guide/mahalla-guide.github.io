import pathlib
ROOT = pathlib.Path(__file__).resolve().parents[1]
admin = (ROOT / "admin/admin.js").read_text(encoding="utf-8")
fn = (ROOT / "supabase/functions/publish-trigger/index.ts").read_text(encoding="utf-8")
cfg = (ROOT / "supabase/config.toml").read_text(encoding="utf-8")
index = (ROOT / "admin/index.html").read_text(encoding="utf-8")

# explicit session token + surfaced error cause in control messages
assert "sb.auth.getSession()" in admin
assert "Authorization:'Bearer '+tok" in admin
assert "controlErrorNote()" in admin
assert "تعذر جلب حالة التشغيل'+controlErrorNote()" in admin
assert "تعذر بدء التنفيذ'+controlErrorNote()" in admin
# status tolerates missing GitHub token; dispatch reports github status
assert 'warning: "github_token_missing"' in fn
assert "github_status: dispatchRes.status" in fn
assert "!adminEmail || !githubToken" not in fn
# platform JWT verification off (function verifies caller itself)
assert "[functions.publish-trigger]" in cfg and "verify_jwt = false" in cfg
assert "admin.js?v=20261227-3" in index
print("admin control error tests passed")
