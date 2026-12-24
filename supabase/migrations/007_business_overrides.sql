-- Admin edit/delete of published businesses (overrides layer).
--
-- Businesses live in static data/businesses/records.json, which rebuilds
-- can rewrite, so admin edits/deletes are stored here and re-applied by
-- scripts/publish_bridge.py on every publish run. Deleting the override
-- row restores the original record (the bridge keeps a snapshot of the
-- pre-override record in data/businesses/overrides-applied.json).
-- Safe to re-run.

create table if not exists public.business_overrides (
  business_id text primary key,
  action text not null check (action in ('edit', 'delete')),
  fields jsonb not null default '{}'::jsonb,
  note text,
  updated_by text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

alter table public.business_overrides enable row level security;

-- Only the admin account (public.is_admin(), migration 001) may read or
-- write overrides from the dashboard. The publish bridge uses the
-- service-role/secret key, which bypasses RLS. No anon access at all.
drop policy if exists admin_all on public.business_overrides;
create policy admin_all on public.business_overrides
  for all using (public.is_admin()) with check (public.is_admin());

revoke all on public.business_overrides from anon;
grant select, insert, update, delete on public.business_overrides to authenticated;
