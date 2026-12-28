#!/usr/bin/env python3
"""Regression: business edit/active/delete buttons must always render.

2026-12-28 screenshot: owner saw only «الصفحة العامة» because the buttons
were wrapped in if(canEdit()) and the role lookup had returned viewer.
Buttons now render disabled with an explanatory title, the list message
names the current role/email, and migration 014 repairs the role lookup
(case/whitespace-insensitive legacy email + admin_users email fallback).
"""
import pathlib, re, sys
ROOT = pathlib.Path(__file__).resolve().parent.parent
js = (ROOT / "admin/admin.js").read_text(encoding="utf-8")
mig = (ROOT / "supabase/migrations/014_admin_role_email_fallback.sql").read_text(encoding="utf-8")
html = (ROOT / "admin/index.html").read_text(encoding="utf-8")
checks = []
def chk(name, ok): checks.append((name, bool(ok)))

chk("edit button rendered unconditionally",
    "abtn('تعديل',openBizEdit);" in js and "if(canEdit()){\n      abtn('تعديل'" not in js)
chk("activate/deactivate rendered", "abtn('تفعيل'" in js and "abtn('إيقاف'" in js)
chk("delete/restore rendered", "abtn('حذف',openBizDelete)" in js and "abtn('استرجاع الأصل',restoreBiz)" in js)
chk("buttons disabled without edit role", "b.disabled=ovError||!canEdit()" in js)
chk("disabled reason in title", "للمالك والمحرر فقط" in js)
chk("role notice in list message", "فأزرار التعديل والحذف والتفعيل معطّلة" in js)
chk("migration email fallback", "lower(trim(email))" in mig and "auth.jwt()->>'email'" in mig)
chk("migration legacy email normalised", "lower(trim(coalesce(" in mig)
chk("asset version bumped", "v=20261228-4" in html and "v=20261228-4" in js)

failed = [n for n, ok in checks if not ok]
for n, ok in checks: print(("PASS " if ok else "FAIL ") + n)
sys.exit(1 if failed else 0)
