-- Repair current_admin_role(): the owner saw only «الصفحة العامة» on the
-- published-businesses page (2026-12-28) because the role lookup returned
-- null -> viewer, hiding edit/delete/activate. Two ways that happens even
-- for the owner: (1) the legacy admin_email comparison was exact-match, so
-- case/whitespace drift in app_private or the JWT email breaks it;
-- (2) the admin_users row is keyed by an old auth user_id (account
-- recreated/re-invited) while the signed-in user has a new uid but the
-- same email. Fix both: compare trimmed/lowercased emails, and fall back
-- to an active admin_users row matched by email when the uid misses.
-- Safe to re-run; grants unchanged from migration 008.

create or replace function public.current_admin_role() returns text
language sql stable security definer set search_path = public as $$
  select case
    when lower(trim(coalesce(auth.jwt()->>'email',''))) =
         lower(trim(coalesce(
           (select value from public.app_private where key = 'admin_email'),
           '')))
      then 'owner'
    else coalesce(
      (select role from public.admin_users
        where user_id = auth.uid() and is_active),
      (select role from public.admin_users
        where lower(trim(email)) =
              lower(trim(coalesce(auth.jwt()->>'email','')))
          and is_active
        limit 1))
  end $$;

revoke all on function public.current_admin_role() from public, anon;
grant execute on function public.current_admin_role()
  to authenticated, service_role;

notify pgrst, 'reload schema';
