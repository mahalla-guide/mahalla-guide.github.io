import pathlib
root=pathlib.Path(__file__).resolve().parents[1]
sql=(root/'supabase/migrations/015_bulk_notifications.sql').read_text()
ts=(root/'supabase/functions/process-queue/index.ts').read_text()
for src in ('excel_import','daily_osm','daily_overture','wikidata'):
    assert src in sql, src
assert 'admin_bulk_summary' in sql and 'admin_bulk_summary' in ts
assert "on conflict (idempotency_key) do nothing" in sql
assert 'bulk_request_summary' in sql and 'bulk_request_summary' in ts
# resident path preserved
assert "'admin_new_request'" in sql and "'submitter_confirmation'" in sql
print('bulk notifications OK')
