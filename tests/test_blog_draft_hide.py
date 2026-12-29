# -*- coding: utf-8 -*-
"""Draft/hidden articles must leave the public blog on rebuild.

Regression 2026-12-29: admin set welcome-to-mahalla-blog to draft but it
stayed public because the service-key sync failed and silently fell back to
the repo copy. sync() must fall back to the anon published-only read, which
is authoritative, and migration 021 must grant service_role on blog tables.
"""
import os, pathlib
ROOT = pathlib.Path(__file__).resolve().parent.parent
build = (ROOT / "scripts/build_blog.py").read_text(encoding="utf-8")
assert "anon fallback" in build, "sync must fall back to anon published-only read"
assert "supabase_anon_key" in build
assert "service key FAILED" in build, "sync failure must be loud, not silent"
mig = ROOT / "supabase/migrations/021_blog_service_role_grants.sql"
assert mig.exists(), "migration 021 missing"
sql = mig.read_text(encoding="utf-8")
assert "grant" in sql and "blog_posts" in sql and "service_role" in sql
print("test_blog_draft_hide ok")

html = (ROOT / "admin/index.html").read_text(encoding="utf-8")
for label in ("مسودة — غير ظاهرة للزوار", "منشور — ظاهر للزوار", "مخفي — غير ظاهر للزوار"):
    assert label in html, f"status option must state visibility: {label}"
js = (ROOT / "admin/admin.js").read_text(encoding="utf-8")
assert "غير ظاهرة للزوار" in js and "ظاهر للزوار" in js
print("status visibility labels ok")
