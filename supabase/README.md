# Notification outbox (Supabase)
Placeholders `__HOOK_SECRET__` and `__ANON_KEY__` in 001_outbox.sql are replaced when applying; real values are never committed.
Function secrets (Supabase > Edge Functions > Secrets only): SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASS, NOTIFY_TO, HOOK_SECRET.
Order: 001 (tables, trigger, RPCs) > deploy `process-queue` > 002 (pg_cron) > 003 (submit_request returns mail state).
