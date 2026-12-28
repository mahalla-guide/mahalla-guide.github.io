-- 015: bulk/source inserts send ONE admin summary per source per hour,
-- instead of one admin_new_request email per row (which exhausted retries
-- during large imports). Resident submissions keep their immediate email.
-- Additive/idempotent: safe to re-run. Old dead-letter rows are untouched.

alter table public.notification_queue
  drop constraint if exists notification_queue_type_check;
alter table public.notification_queue
  add constraint notification_queue_type_check
  check (type in ('admin_new_request','submitter_confirmation','admin_bulk_summary'));

create or replace function public.is_bulk_source(p_source text) returns boolean
language sql immutable as $$
  select coalesce(p_source,'') in
    ('excel_import','daily_osm','daily_overture','wikidata')
$$;

create or replace function public.enqueue_request_notifications() returns trigger
language plpgsql security definer set search_path=public,extensions as $$
declare v_email text; v_to text; v_url text; v_sec text; v_anon text; v_bulk boolean;
begin
  select value into v_to from public.app_private where key='notify_to';
  v_bulk := public.is_bulk_source(new.source);
  if v_bulk then
    -- One summary per source per clock hour; later rows in the hour are
    -- included when the worker builds the summary from requests.
    insert into public.notification_queue(request_id,request_no,recipient,type,idempotency_key,next_retry_at)
      values (new.id,new.request_no,v_to,'admin_bulk_summary',
              'bulk:'||new.source||':'||to_char(date_trunc('hour',now()),'YYYYMMDDHH24'),
              now() + interval '5 minutes')
      on conflict (idempotency_key) do nothing;
  else
    insert into public.notification_queue(request_id,request_no,recipient,type,idempotency_key)
      values (new.id,new.request_no,v_to,'admin_new_request',new.id||':admin')
      on conflict (idempotency_key) do nothing;
    v_email := substring(coalesce(new.payload->>'وسيلة تواصل معك (هاتف أو بريد)','') from '[A-Za-z0-9._%+-]{1,64}@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}');
    if v_email is not null and length(v_email) <= 120 then
      insert into public.notification_queue(request_id,request_no,recipient,type,idempotency_key)
        values (new.id,new.request_no,v_email,'submitter_confirmation',new.id||':confirm')
        on conflict (idempotency_key) do nothing;
    end if;
  end if;
  begin
    if to_regproc('net.http_post') is not null then
      select value into v_url from public.app_private where key='fn_url';
      select value into v_sec from public.app_private where key='hook_secret';
      select value into v_anon from public.app_private where key='anon_key';
      perform net.http_post(url:=v_url, headers:=jsonb_build_object('Content-Type','application/json','Authorization','Bearer '||v_anon,'x-hook-secret',v_sec), body:='{"mode":"kick"}'::jsonb, timeout_milliseconds:=5000);
    end if;
  exception when others then null; end;
  return new;
end $$;
revoke all on function public.enqueue_request_notifications() from public, anon, authenticated;

-- Summary content for the worker (service role only).
create or replace function public.bulk_request_summary(p_source text, p_since timestamptz)
returns jsonb language sql stable security definer set search_path=public as $$
  select jsonb_build_object(
    'source', p_source,
    'count', count(*),
    'approved', count(*) filter (where status='معتمد للنشر'),
    'published', count(*) filter (where status='تم النشر'),
    'new', count(*) filter (where status='جديد'),
    'items', coalesce(jsonb_agg(jsonb_build_object(
        'request_no', request_no, 'business_name', business_name, 'status', status)
        order by created_at) filter (where rn <= 50), '[]'::jsonb))
  from (select *, row_number() over (order by created_at) rn
        from public.requests
        where source=p_source and created_at >= p_since) s
$$;
revoke all on function public.bulk_request_summary(text,timestamptz) from public, anon, authenticated;
grant execute on function public.bulk_request_summary(text,timestamptz) to service_role;

notify pgrst, 'reload schema';
