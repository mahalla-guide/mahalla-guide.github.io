-- Bulk delete of non-published requests (owner/editor only).
-- Published/approved requests are protected server-side; every deletion
-- leaves an audit row (who/when/what) even though the request is gone.

create table if not exists public.request_deletion_audit (
  id bigint generated always as identity primary key,
  request_id uuid,
  request_no text,
  business_name text,
  status text,
  source text,
  deleted_by uuid,
  deleted_by_email text,
  deleted_at timestamptz not null default now()
);
alter table public.request_deletion_audit enable row level security;
drop policy if exists deletion_audit_read on public.request_deletion_audit;
create policy deletion_audit_read on public.request_deletion_audit
  for select using (public.has_role(array['owner','editor']));
revoke all on public.request_deletion_audit from anon;
grant select on public.request_deletion_audit to authenticated;
grant select, insert on public.request_deletion_audit to service_role;

create or replace function public.delete_requests(p_ids uuid[])
returns jsonb
language plpgsql security definer set search_path = public as $$
declare
  v_deleted uuid[] := '{}';
  v_skipped jsonb := '[]'::jsonb;
  r record;
begin
  if not public.has_role(array['owner','editor']) then
    raise exception 'forbidden: bulk delete is owner/editor only'
      using errcode = '42501';
  end if;
  if p_ids is null or array_length(p_ids, 1) is null then
    return jsonb_build_object('deleted', '[]'::jsonb, 'skipped', v_skipped);
  end if;
  if array_length(p_ids, 1) > 200 then
    raise exception 'too many requests in one bulk delete (max 200)'
      using errcode = '22023';
  end if;

  for r in
    select id, request_no, business_name, status, source
    from public.requests where id = any(p_ids)
  loop
    if r.status in ('معتمد للنشر', 'تم النشر') then
      v_skipped := v_skipped || jsonb_build_object(
        'id', r.id, 'request_no', r.request_no, 'status', r.status,
        'reason', 'protected: approved/published requests cannot be deleted');
    elsif r.status in ('جديد', 'قيد المراجعة', 'يحتاج استكمال', 'مرفوض') then
      insert into public.request_deletion_audit
        (request_id, request_no, business_name, status, source,
         deleted_by, deleted_by_email)
      values (r.id, r.request_no, r.business_name, r.status, r.source,
              auth.uid(), auth.jwt() ->> 'email');
      delete from public.requests where id = r.id;
      v_deleted := v_deleted || r.id;
    else
      v_skipped := v_skipped || jsonb_build_object(
        'id', r.id, 'request_no', r.request_no, 'status', r.status,
        'reason', 'unknown status: not deletable');
    end if;
  end loop;

  return jsonb_build_object(
    'deleted', to_jsonb(v_deleted), 'skipped', v_skipped);
end $$;

revoke all on function public.delete_requests(uuid[]) from public, anon;
grant execute on function public.delete_requests(uuid[]) to authenticated;
-- No direct DELETE grant/policy on requests for authenticated: deletion
-- only happens through this checked RPC.
notify pgrst, 'reload schema';
