import pathlib
root=pathlib.Path(__file__).resolve().parents[1]
sql=(root/'supabase/migrations/015_bulk_notifications.sql').read_text()
ts=(root/'supabase/functions/process-queue/index.ts').read_text()
for src in ('excel_import','daily_osm','daily_overture','wikidata'):
    assert src in sql, src
assert 'admin_bulk_summary' in sql and 'admin_bulk_summary' in ts
assert 'bulk_request_summary' in sql and 'bulk_request_summary' in ts
# resident path preserved
assert "'admin_new_request'" in sql and "'submitter_confirmation'" in sql
# schema-adaptive: discovers actual queue table/columns live instead of
# assuming 001 column names
assert 'information_schema.columns' in sql
for col in ('recipient_email','dedupe_key','next_attempt_at',
            'notification_type','attempt_count'):
    assert col in sql, col
# app_private is read-only here: notify_to etc. preserved, never overwritten
assert "app_private_value('notify_to')" in sql
assert "app_private_value('fn_url')" in sql
assert "app_private_value('hook_secret')" in sql
assert "app_private_value('anon_key')" in sql
assert 'insert into public.app_private' not in sql
assert 'update public.app_private' not in sql
assert 'delete from public.app_private' not in sql
# no static insert assuming canonical queue columns
assert 'insert into public.notification_queue(' not in sql
print('bulk notifications OK')
