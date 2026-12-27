"""Bulk delete of requests: UI + server guards (static checks).

Run: python3 tests/test_bulk_delete_requests.py
"""
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
js = (ROOT / "admin/admin.js").read_text(encoding="utf-8")
html = (ROOT / "admin/index.html").read_text(encoding="utf-8")
sql = (ROOT / "supabase/migrations/012_bulk_delete_requests.sql").read_text(
    encoding="utf-8")

fails = []


def check(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name)


check("delete button in bulk bar", 'id="bulk-delete"' in html and "حذف المحدد" in html)
check("button hidden for non-editors", "d.hidden=!canEdit()" in js)
check("handler rechecks role", "الحذف المتعدد للمالك والمحرر فقط" in js)
for st in ["جديد", "قيد المراجعة", "يحتاج استكمال", "مرفوض"]:
    check(f"deletable status {st}", st in js and st in sql)
check("protected statuses explained in UI",
      "«معتمد للنشر» و«تم النشر» محمية من الحذف" in js)
check("confirm by typing count", "للتأكيد اكتب عدد الطلبات" in js)
check("uses RPC not direct delete",
      "sb.rpc('delete_requests'" in js and ".delete()" not in js.split("bulk-delete")[1].split("$('r-search')")[0])
check("server role check owner/editor",
      "has_role(array['owner','editor'])" in sql)
check("server blocks approved/published",
      "r.status in ('معتمد للنشر', 'تم النشر')" in sql)
check("audit table + insert before delete",
      "request_deletion_audit" in sql
      and sql.index("insert into public.request_deletion_audit")
      < sql.index("delete from public.requests"))
check("no direct delete grant to authenticated on requests",
      not re.search(r"grant[^;]*delete[^;]*on public\.requests[^;]*authenticated", sql))
check("asset version bumped", "admin.js?v=20261227-2" in html)

sys.exit(1 if fails else 0)
