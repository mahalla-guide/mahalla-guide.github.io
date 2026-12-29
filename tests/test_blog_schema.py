"""blog_posts live schema must carry excerpt + updated_at (migration 018)."""
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
sql = (ROOT / "supabase/migrations/018_blog_posts_excerpt_updated_at.sql").read_text(encoding="utf-8")
admin = (ROOT / "admin/admin.js").read_text(encoding="utf-8")
build = (ROOT / "scripts/build_blog.py").read_text(encoding="utf-8")

# Code really depends on both columns.
assert "excerpt" in admin and "updated_at" in admin
assert "excerpt" in build and "updated_at" in build

# Migration adds them idempotently, backfills, keeps updated_at fresh.
assert "add column if not exists excerpt" in sql
assert "add column if not exists updated_at" in sql
assert "update public.blog_posts" in sql
assert "blog_posts_set_updated_at" in sql
assert "notify pgrst" in sql
print("test_blog_schema ok")
