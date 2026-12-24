-- Admin users with role-based permissions (owner/editor/reviewer/viewer).
--
-- Until now there was a single admin account: public.is_admin() compared the
-- JWT email with app_private.admin_email, and RLS on requests /
-- business_overrides / notifications relied on it. This migration adds
-- public.admin_users and role helpers, then re-points the policies:
--   owner    : everything, including managing users
--   editor   : approve/reject requests, edit/delete/activate businesses,
--              publish now + daily update (Edge Function enforces the last two)
--   reviewer : review requests (قيد المراجعة / يحتاج استكمال / مرفوض + notes),
--              cannot approve for publishing, cannot touch businesses
--   viewer   : read-only
-- Back-compat: the legacy owner email (app_private.admin_email) always
-- counts as an active owner, so Yusuf can never be locked out even if his
-- admin_users row is missing/inactive. Safe to re-run.

create table if not exists public.admin_users (
  user_id uuid primary key references auth.users(id) on delete cascade,
  email text not null unique,
  role text not null check (role in ('owner','editor','reviewer','viewer')),
  is_active boolean not null default true,
  created_by text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
alter table public.admin_users enable row level security;

-- Seed the current owner if the auth user already exists.
insert into public.admin_users (user_id, email, role, created_by)
select id, lower(email), 'owner', 'migration-008'
from auth.users
where lower(email) = 'yusuffezzat.wedding3@gmail.com'
on conflict (user_id) do nothing;

-- Role of the caller: legacy owner email wins, else the active row.
create or replace function public.current_admin_role() returns text
language sql stable security definer set search_path = public as $$
  select case
    when coalesce(auth.jwt()->>'email','') =
         (select value from public.app_private where key = 'admin_email')
      then 'owner'
    else (select role from public.admin_users
          where user_id = auth.uid() and is_active)
  end $$;

create or replace function public.has_role(roles text[]) returns boolean
language sql stable security definer set search_path = public as $$
  select public.current_admin_role() = any (roles) $$;

-- Redefine is_admin(): any active role (or the legacy owner email).
create or replace function public.is_admin() returns boolean
language sql stable security definer set search_path = public as $$
  select public.current_admin_role() is not null $$;

revoke all on function public.current_admin_role(), public.has_role(text[]),
  public.is_admin() from public, anon;
grant execute on function public.current_admin_role(), public.has_role(text[]),
  public.is_admin() to authenticated, service_role;

-- admin_users RLS: read own row; owner manages all. Writes from the
-- dashboard go through the admin-users Edge Function (service key), but
-- owner policies keep direct SQL/dashboard access consistent.
drop policy if exists admin_users_read_own on public.admin_users;
create policy admin_users_read_own on public.admin_users
  for select using (user_id = auth.uid() or public.has_role(array['owner']));
drop policy if exists admin_users_owner_all on public.admin_users;
create policy admin_users_owner_all on public.admin_users
  for all using (public.has_role(array['owner']))
  with check (public.has_role(array['owner']));
revoke all on public.admin_users from anon;
grant select, insert, update, delete on public.admin_users
  to authenticated, service_role;

-- requests: every active role reads; owner/editor/reviewer update (the
-- trigger below restricts which statuses/columns each role may change).
-- Existing policy names predate the migrations folder, so drop them all
-- dynamically before recreating.
do $$
declare p record;
begin
  for p in select policyname from pg_policies
           where schemaname = 'public' and tablename = 'requests'
  loop
    execute format('drop policy %I on public.requests', p.policyname);
  end loop;
end $$;
alter table public.requests enable row level security;
create policy requests_read on public.requests
  for select using (public.is_admin());
create policy requests_update on public.requests
  for update using (public.has_role(array['owner','editor','reviewer']))
  with check (public.has_role(array['owner','editor','reviewer']));
revoke all on public.requests from anon;
grant select, update on public.requests to authenticated;
grant select, insert, update, delete on public.requests to service_role;

-- Guard trigger: authenticated callers may only change status /
-- reviewer_note / reviewed_at, and reviewers may not approve for
-- publishing (معتمد للنشر / تم النشر). Service-key writes (publish bridge
-- marking تم النشر, daily proposals) have no auth.uid() and pass through.
create or replace function public.guard_request_update() returns trigger
language plpgsql security definer set search_path = public as $$
declare v_role text := public.current_admin_role();
begin
  if auth.uid() is null then return new; end if;
  if v_role is null or v_role = 'viewer' then
    raise exception 'forbidden: read-only role' using errcode = '42501';
  end if;
  if (to_jsonb(new) - 'status' - 'reviewer_note' - 'reviewed_at')
     is distinct from
     (to_jsonb(old) - 'status' - 'reviewer_note' - 'reviewed_at') then
    raise exception 'forbidden: only status, reviewer_note, reviewed_at may change'
      using errcode = '42501';
  end if;
  if v_role = 'reviewer'
     and new.status in ('معتمد للنشر','تم النشر')
     and new.status is distinct from old.status then
    raise exception 'forbidden: reviewer cannot approve for publishing'
      using errcode = '42501';
  end if;
  return new;
end $$;
drop trigger if exists trg_guard_request_update on public.requests;
create trigger trg_guard_request_update
  before update on public.requests
  for each row execute function public.guard_request_update();

-- business_overrides: all roles read; only owner/editor write.
drop policy if exists admin_all on public.business_overrides;
drop policy if exists overrides_read on public.business_overrides;
drop policy if exists overrides_write on public.business_overrides;
create policy overrides_read on public.business_overrides
  for select using (public.is_admin());
create policy overrides_write on public.business_overrides
  for all using (public.has_role(array['owner','editor']))
  with check (public.has_role(array['owner','editor']));
revoke all on public.business_overrides from anon;
grant select, insert, update, delete on public.business_overrides
  to authenticated, service_role;

-- Notifications contain recipient addresses: owner/editor/reviewer read,
-- viewer does not. Retry/requeue RPCs become owner/editor only.
drop policy if exists admin_read on public.notification_queue;
create policy admin_read on public.notification_queue
  for select using (public.has_role(array['owner','editor','reviewer']));
drop policy if exists admin_read on public.notification_attempts;
create policy admin_read on public.notification_attempts
  for select using (public.has_role(array['owner','editor','reviewer']));
drop policy if exists admin_read on public.service_health;
create policy admin_read on public.service_health
  for select using (public.has_role(array['owner','editor','reviewer']));
drop policy if exists admin_read on public.admin_alerts;
create policy admin_read on public.admin_alerts
  for select using (public.has_role(array['owner','editor','reviewer']));

create or replace function public.admin_retry_notification(p_id uuid) returns text
language plpgsql security definer set search_path = public as $$
begin
  if not public.has_role(array['owner','editor']) then
    raise exception 'forbidden' using errcode = '42501';
  end if;
  update public.notification_queue
     set status = 'pending',
         retry_count = case when status = 'dead_letter' then 0 else retry_count end,
         next_retry_at = now(), locked_until = null
   where id = p_id and status in ('failed','dead_letter','pending');
  return case when found then 'queued' else 'not_retryable' end;
end $$;
create or replace function public.admin_requeue_pending() returns int
language plpgsql security definer set search_path = public as $$
declare n int;
begin
  if not public.has_role(array['owner','editor']) then
    raise exception 'forbidden' using errcode = '42501';
  end if;
  update public.notification_queue set next_retry_at = now()
   where status in ('pending','failed');
  get diagnostics n = row_count; return n;
end $$;
revoke all on function public.admin_retry_notification(uuid),
  public.admin_requeue_pending() from public, anon;
grant execute on function public.admin_retry_notification(uuid),
  public.admin_requeue_pending() to authenticated;
