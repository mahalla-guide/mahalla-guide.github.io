"""Migration 013: Facebook-only admin import RPC signature (static checks).

Run: python3 tests/test_import_facebook_only.py
"""
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sql = (ROOT / "supabase/migrations/013_import_facebook_only.sql").read_text(
    encoding="utf-8")
admin_js = (ROOT / "admin/admin.js").read_text(encoding="utf-8")

fails = []


def check(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name)


check(
    "013 defines import_requests(p_rows jsonb, p_batch text)",
    re.search(
        r"create or replace function public\.import_requests"
        r"\(\s*p_rows jsonb,\s*p_batch text\s*\)",
        sql,
    ) is not None,
)
check(
    "013 does not define a one-argument import_requests overload",
    re.search(
        r"create or replace function public\.import_requests"
        r"\(\s*(?:rows|p_rows) jsonb\s*\)",
        sql,
    ) is None,
)
check(
    "013 drops the legacy one-argument overload",
    "drop function if exists public.import_requests(jsonb);" in sql,
)
check(
    "admin calls the RPC with p_rows and p_batch",
    "sb.rpc('import_requests',{p_rows:" in admin_js
    and ",p_batch:batch})" in admin_js,
)
check(
    "grants target the two-argument RPC",
    "revoke all on function public.import_requests(jsonb, text)" in sql
    and "grant execute on function public.import_requests(jsonb, text)" in sql,
)
check(
    "phone-or-Facebook validation is present",
    "not v_phone_ok and v_fb = ''" in sql
    and "يلزم رقم هاتف صحيح أو صفحة فيسبوك خاصة بالنشاط" in sql,
)
check(
    "admin-added villages remain importable (migration 010 helper)",
    "not public.is_publishable_area(v_loc)" in sql,
)
check(
    "PostgREST schema reload is requested",
    "notify pgrst, 'reload schema';" in sql,
)
check(
    "013 unwraps a {rowNum, payload} wrapper before reading keys",
    "if jsonb_typeof(v_row->'payload') = 'object' then" in sql
    and "v_row := v_row->'payload';" in sql,
)
check(
    "013 reads the Arabic payload keys exactly as migration 009",
    all(
        f"v_row->>'{key}'" in sql
        for key in (
            "اسم النشاط",
            "القطاع",
            "التخصص",
            "المنطقة",
            "رقم هاتف النشاط",
            "الموقع أو صفحة فيسبوك",
            "موافقة نشر رقم الهاتف",
            "العنوان بالتفصيل",
            "وصف مختصر للنشاط",
            "مصدر البيانات",
        )
    ),
)
check(
    "013 never reads flat English row keys",
    not re.search(
        r"v_row->>'(?:name|category_label|area|phone|facebook)'", sql
    ),
)
check(
    "admin sends each chosen row's payload, not the wrapper",
    "p_rows:chosen.map(function(r){return r.payload})" in admin_js,
)

sys.exit(1 if fails else 0)
