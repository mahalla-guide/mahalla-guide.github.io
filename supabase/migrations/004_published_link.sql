-- Publish bridge: link an approved request to its published business record.
-- Apply manually in Supabase (SQL editor) once. The bridge tolerates the
-- absence of these columns (it then updates status only), but applying this
-- migration is what lets the dashboard/report show where a request landed.
alter table public.requests
  add column if not exists published_business_id text,
  add column if not exists published_url text,
  add column if not exists published_at timestamptz;

create index if not exists requests_status_idx on public.requests (status);
create index if not exists requests_published_business_idx
  on public.requests (published_business_id);
