-- 015: bulk/source inserts send ONE admin summary per source per hour,
-- instead of one admin_new_request email per row (which exhausted retries
-- during large imports). Resident submissions keep their immediate email.
--
-- Schema-adaptive: the live database was patched by hand over time, so this
-- migration does NOT assume the exact column names from 001_outbox.sql.
-- It discovers the actual notification-queue table/columns and the actual
-- private-config key/value columns at apply/run time, and it only READS
-- app_private values (notify_to, fn_url, hook_secret, anon_key) -- it never
-- inserts, updates or overwrites them. Additive/idempotent: safe to re-run.
-- Old dead-letter rows are untouched.

create or replace function public.is_bulk_source(p_source text) returns boolean
language sql immutable as $$
  select coalesce(p_source,'') in
    ('excel_import','daily_osm','daily_overture','wikidata')
$$;

-- Actual queue table live (canonical name first).
create or replace function public.notification_queue_table() returns text
language sql stable security definer set search_path=public as $$
  select t from unnest(array['notification_queue','notification_outbox',
                             'email_queue','outbox']) as t
  where to_regclass('public.'||t) is not null
  limit 1
$$;

-- Canonical queue only if no queue table exists at all live.
do $$
begin
  if public.notification_queue_table() is null then
    create table public.notification_queue (
      id uuid primary key default gen_random_uuid(),
      request_id uuid references public.requests(id) on delete cascade,
      request_no text,
      recipient text,
      type text,
      status text not null default 'pending',
      retry_count int not null default 0,
      last_error text,
      created_at timestamptz not null default now(),
      last_attempt_at timestamptz,
      next_retry_at timestamptz not null default now(),
      sent_at timestamptz,
      locked_until timestamptz,
      idempotency_key text unique
    );
  end if;
end $$;

-- First existing column of the queue table among candidate names.
create or replace function public.notification_queue_column(p_candidates text[])
returns text language sql stable security definer set search_path=public as $$
  select column_name
  from information_schema.columns
  where table_schema='public'
    and table_name=public.notification_queue_table()
    and column_name = any(p_candidates)
  order by array_position(p_candidates, column_name)
  limit 1
$$;

-- Read-only lookup in the private config table, whatever its actual
-- key/value column names are. Preserves notify_to/fn_url/hook_secret/
-- anon_key exactly as stored live; never writes to the table.
create or replace function public.app_private_value(p_key text) returns text
language plpgsql stable security definer set search_path=public as $$
declare
  v_table text; v_key_col text; v_val_col text; v_out text;
begin
  select t into v_table
  from unnest(array['app_private','private_config']) as t
  where to_regclass('public.'||t) is not null
  limit 1;
  if v_table is null then return null; end if;
  select column_name into v_key_col from information_schema.columns
   where table_schema='public' and table_name=v_table
     and column_name in ('key','name','config_key')
   order by array_position(array['key','name','config_key'], column_name)
   limit 1;
  select column_name into v_val_col from information_schema.columns
   where table_schema='public' and table_name=v_table
     and column_name in ('value','val','config_value')
   order by array_position(array['value','val','config_value'], column_name)
   limit 1;
  if v_key_col is null or v_val_col is null then return null; end if;
  execute format('select %I::text from public.%I where %I=$1 limit 1',
                 v_val_col, v_table, v_key_col)
    into v_out using p_key;
  return v_out;
end $$;

-- Insert one queue row using only columns that actually exist live,
-- mapping each logical field to its actual column name.
create or replace function public.enqueue_notification_row(
  p_request jsonb, p_recipient text, p_type text, p_key text,
  p_delay_minutes int default 0) returns void
language plpgsql security definer set search_path=public as $$
declare
  v_table text := public.notification_queue_table();
  v_type_col text;
  v_dedupe_col text;
  v_created_col text;
  v_exists boolean;
  v_cols text[] := '{}';
  v_vals text[] := '{}';
  spec record;
  v_col text;
  v_dtype text;
begin
  if v_table is null then return; end if;
  v_type_col := public.notification_queue_column(
    array['type','kind','notification_type']);
  v_dedupe_col := public.notification_queue_column(
    array['idempotency_key','dedupe_key','unique_key']);
  v_created_col := public.notification_queue_column(
    array['created_at','created','queued_at']);

  -- Dedupe: by idempotency/dedupe key when the column exists; otherwise
  -- one bulk summary per clock hour by type + creation time.
  if v_dedupe_col is not null then
    perform pg_advisory_xact_lock(hashtext(p_key));
    execute format('select exists(select 1 from public.%I where %I=$1)',
                   v_table, v_dedupe_col)
      into v_exists using p_key;
    if v_exists then return; end if;
  elsif p_type='admin_bulk_summary' and v_type_col is not null
        and v_created_col is not null then
    perform pg_advisory_xact_lock(hashtext(p_key));
    execute format(
      'select exists(select 1 from public.%I where %I=$1 and %I >= date_trunc(''hour'',now()))',
      v_table, v_type_col, v_created_col)
      into v_exists using p_type;
    if v_exists then return; end if;
  end if;

  for spec in
    select * from (values
      (array['request_id','request_uuid'], p_request->>'id'),
      (array['request_no','request_number'],
         coalesce(p_request->>'request_no', p_request->>'request_number')),
      (array['recipient','recipient_email','to_email','email'], p_recipient),
      (array['type','kind','notification_type'], p_type),
      (array['idempotency_key','dedupe_key','unique_key'], p_key),
      (array['next_retry_at','next_attempt_at','scheduled_at'],
         (now() + make_interval(mins => p_delay_minutes))::text),
      (array['status','state'], 'pending'),
      (array['retry_count','attempt_count','attempts'], '0'),
      (array['created_at','created','queued_at'], now()::text),
      (array['channel'], 'email'),
      (array['subject'],
         case when p_type='admin_bulk_summary'
              then 'ملخص إدخال جماعي: دليل المحلة الكبرى'
              else 'تنبيه: دليل المحلة الكبرى' end),
      (array['body','text_body','message'],
         'إشعار من دليل المحلة الكبرى — التفاصيل في لوحة الإدارة.'),
      (array['payload','metadata','data'],
         jsonb_build_object('request_no',
             coalesce(p_request->>'request_no', p_request->>'request_number'),
           'source', coalesce(p_request->>'source', p_request->>'origin'),
           'type', p_type)::text)
    ) as s(candidates, val)
  loop
    if spec.val is null then continue; end if;
    v_col := public.notification_queue_column(spec.candidates);
    if v_col is null or v_col = any(v_cols) then continue; end if;
    select data_type into v_dtype from information_schema.columns
     where table_schema='public' and table_name=v_table
       and column_name=v_col;
    v_cols := v_cols || v_col;
    v_vals := v_vals || case
      when v_dtype='uuid' then format('%L::uuid', spec.val)
      when v_dtype in ('timestamp with time zone','timestamp without time zone')
        then format('%L::timestamptz', spec.val)
      when v_dtype in ('integer','bigint','smallint')
        then format('%L::int', spec.val)
      when v_dtype in ('jsonb','json') then format('%L::jsonb', spec.val)
      else format('%L', spec.val)
    end;
  end loop;

  if array_length(v_cols,1) is null then return; end if;
  execute format('insert into public.%I (%s) values (%s)',
                 v_table,
                 (select string_agg(format('%I',c),',') from unnest(v_cols) c),
                 array_to_string(v_vals,','));
end $$;

-- Allow the new summary type: drop whichever check constraint currently
-- restricts the type/kind column, then re-add one covering the required
-- types plus any type values already present live.
do $$
declare
  v_table text := public.notification_queue_table();
  v_type_col text;
  con record;
  v_values text;
begin
  if v_table is null then return; end if;
  for con in
    select conname from pg_constraint
     where conrelid=('public.'||v_table)::regclass and contype='c'
       and pg_get_constraintdef(oid) ilike '%admin_new_request%'
  loop
    execute format('alter table public.%I drop constraint %I',
                   v_table, con.conname);
  end loop;
  v_type_col := public.notification_queue_column(
    array['type','kind','notification_type']);
  if v_type_col is null then return; end if;
  execute format(
    'select string_agg(distinct quote_literal(v), '','') from ('
    || 'select %I::text as v from public.%I where %I is not null '
    || 'union select unnest(array[''admin_new_request'','
    || '''submitter_confirmation'',''admin_bulk_summary''])) s',
    v_type_col, v_table, v_type_col)
    into v_values;
  execute format(
    'alter table public.%I add constraint notification_queue_type_check '
    || 'check (%I in (%s))', v_table, v_type_col, v_values);
exception when duplicate_object then null;
end $$;

create or replace function public.enqueue_request_notifications() returns trigger
language plpgsql security definer set search_path=public,extensions as $$
declare
  v_row jsonb := to_jsonb(new);
  v_payload jsonb := coalesce(v_row->'payload', v_row->'data', '{}'::jsonb);
  v_source text := coalesce(v_row->>'source', v_row->>'origin', '');
  v_id text := coalesce(v_row->>'id','');
  v_email text; v_to text; v_url text; v_sec text; v_anon text;
begin
  -- Preserve the live notify_to; fall back to the site inbox only if unset.
  v_to := coalesce(nullif(public.app_private_value('notify_to'),''),
                   'info@daleelelmahalla.com');
  begin
    if public.is_bulk_source(v_source) then
      -- One summary per source per clock hour; later rows in the hour are
      -- included when the worker builds the summary from requests.
      perform public.enqueue_notification_row(
        v_row, v_to, 'admin_bulk_summary',
        'bulk:'||v_source||':'||to_char(date_trunc('hour',now()),'YYYYMMDDHH24'),
        5);
    else
      perform public.enqueue_notification_row(
        v_row, v_to, 'admin_new_request', v_id||':admin', 0);
      v_email := substring(coalesce(
          v_payload->>'وسيلة تواصل معك (هاتف أو بريد)',
          v_payload->>'وسيلة التواصل',
          v_payload->>'contact', v_payload->>'email',
          v_payload->>'submitter_email', '')
        from '[A-Za-z0-9._%+-]{1,64}@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}');
      if v_email is not null and length(v_email) <= 120 then
        perform public.enqueue_notification_row(
          v_row, v_email, 'submitter_confirmation', v_id||':confirm', 0);
      end if;
    end if;
  exception when others then
    -- A notification-schema problem must never block a resident submission.
    raise warning 'enqueue_request_notifications: %', sqlerrm;
  end;
  -- Best-effort immediate kick; the every-minute cron is the safety net.
  -- Reads (never overwrites) fn_url / hook_secret / anon_key as stored.
  begin
    if to_regproc('net.http_post') is not null then
      v_url := public.app_private_value('fn_url');
      v_sec := public.app_private_value('hook_secret');
      v_anon := public.app_private_value('anon_key');
      if v_url is not null and v_sec is not null and v_anon is not null then
        perform net.http_post(url:=v_url,
          headers:=jsonb_build_object('Content-Type','application/json',
            'Authorization','Bearer '||v_anon,'x-hook-secret',v_sec),
          body:='{"mode":"kick"}'::jsonb, timeout_milliseconds:=5000);
      end if;
    end if;
  exception when others then null; end;
  return new;
end $$;
revoke all on function public.enqueue_request_notifications() from public, anon, authenticated;

-- Ensure the trigger exists (replacing the function above already updates
-- an existing trigger that points at it).
do $$
begin
  if not exists (select 1 from pg_trigger
                  where tgname='trg_enqueue_notifications'
                    and tgrelid='public.requests'::regclass
                    and not tgisinternal) then
    create trigger trg_enqueue_notifications
      after insert on public.requests
      for each row execute function public.enqueue_request_notifications();
  end if;
end $$;

-- Summary content for the worker (service role only). Reads requests via
-- to_jsonb so actual column-name variants live do not break it.
create or replace function public.bulk_request_summary(p_source text, p_since timestamptz)
returns jsonb language sql stable security definer set search_path=public as $$
  with req_rows as (
    select j,
           coalesce(j->>'status','') as status,
           coalesce(j->>'request_no', j->>'request_number') as request_no,
           coalesce(j->>'business_name', j->>'name',
                    j->'payload'->>'اسم النشاط') as business_name,
           coalesce(coalesce(j->>'created_at', j->>'created')::timestamptz,
                    'epoch'::timestamptz) as created_at
    from (select to_jsonb(r) as j from public.requests r) s
    where coalesce(j->>'source', j->>'origin') = p_source
      and coalesce(coalesce(j->>'created_at', j->>'created')::timestamptz,
                   'epoch'::timestamptz) >= p_since
  ), ranked as (
    select *, row_number() over (order by created_at) rn from req_rows
  )
  select jsonb_build_object(
    'source', p_source,
    'count', count(*),
    'approved', count(*) filter (where status='معتمد للنشر'),
    'published', count(*) filter (where status='تم النشر'),
    'new', count(*) filter (where status='جديد'),
    'items', coalesce(jsonb_agg(jsonb_build_object(
        'request_no', request_no, 'business_name', business_name,
        'status', status) order by created_at)
        filter (where rn <= 50), '[]'::jsonb))
  from ranked
$$;
revoke all on function public.bulk_request_summary(text,timestamptz) from public, anon, authenticated;
grant execute on function public.bulk_request_summary(text,timestamptz) to service_role;
revoke all on function public.notification_queue_table(),
  public.notification_queue_column(text[]), public.app_private_value(text),
  public.enqueue_notification_row(jsonb,text,text,text,int),
  public.is_bulk_source(text)
  from public, anon, authenticated;
grant execute on function public.notification_queue_table(),
  public.notification_queue_column(text[]), public.app_private_value(text),
  public.enqueue_notification_row(jsonb,text,text,text,int),
  public.is_bulk_source(text)
  to service_role;

notify pgrst, 'reload schema';
