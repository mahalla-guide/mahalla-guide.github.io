-- Mahalla Guide: notification outbox, health, admin RPCs. ADDITIVE ONLY (no drops, no data changes).
-- Placeholders replaced at apply time: __HOOK_SECRET__, __ANON_KEY__
create extension if not exists pg_net with schema extensions;

create table if not exists public.app_private (key text primary key, value text not null);
alter table public.app_private enable row level security;           -- no policies: invisible to anon/authenticated
insert into public.app_private(key,value) values
  ('hook_secret','__HOOK_SECRET__'),('anon_key','__ANON_KEY__'),
  ('fn_url','https://icpqzsemkqnelijqzllh.supabase.co/functions/v1/process-queue'),
  ('admin_email','yusuffezzat.wedding3@gmail.com'),('notify_to','info@daleelelmahalla.com')
on conflict (key) do nothing;

create or replace function public.is_admin() returns boolean language sql stable security definer set search_path=public as $$
  select coalesce(auth.jwt()->>'email','') = (select value from public.app_private where key='admin_email') $$;

create table if not exists public.notification_queue (
  id uuid primary key default gen_random_uuid(),
  request_id uuid not null references public.requests(id) on delete cascade,
  request_no text not null,
  recipient text not null,
  type text not null check (type in ('admin_new_request','submitter_confirmation')),
  status text not null default 'pending' check (status in ('pending','processing','sent','failed','dead_letter')),
  retry_count int not null default 0,
  last_error text,
  created_at timestamptz not null default now(),
  last_attempt_at timestamptz,
  next_retry_at timestamptz not null default now(),
  sent_at timestamptz,
  locked_until timestamptz,
  idempotency_key text not null unique
);
create index if not exists nq_due on public.notification_queue (status, next_retry_at);

create table if not exists public.notification_attempts (
  id bigserial primary key,
  notification_id uuid not null references public.notification_queue(id) on delete cascade,
  attempted_at timestamptz not null default now(),
  ok boolean not null, error text, duration_ms int
);
create table if not exists public.service_health (
  component text primary key check (component in ('database','mail')),
  state text not null default 'connected' check (state in ('connected','degraded','unavailable','recovering')),
  last_ok_at timestamptz, last_fail_at timestamptz, last_error text,
  state_since timestamptz not null default now(), consecutive_failures int not null default 0,
  incident_started_at timestamptz
);
insert into public.service_health(component) values ('database'),('mail') on conflict do nothing;
create table if not exists public.admin_alerts (
  id bigserial primary key, kind text not null, detail text, created_at timestamptz not null default now(), sent_at timestamptz
);
alter table public.notification_queue enable row level security;
alter table public.notification_attempts enable row level security;
alter table public.service_health enable row level security;
alter table public.admin_alerts enable row level security;
drop policy if exists admin_read on public.notification_queue;     create policy admin_read on public.notification_queue for select using (public.is_admin());
drop policy if exists admin_read on public.notification_attempts;  create policy admin_read on public.notification_attempts for select using (public.is_admin());
drop policy if exists admin_read on public.service_health;         create policy admin_read on public.service_health for select using (public.is_admin());
drop policy if exists admin_read on public.admin_alerts;           create policy admin_read on public.admin_alerts for select using (public.is_admin());

-- enqueue in the SAME transaction as the request insert (transactional outbox)
create or replace function public.enqueue_request_notifications() returns trigger
language plpgsql security definer set search_path=public,extensions as $$
declare v_email text; v_to text; v_url text; v_sec text; v_anon text;
begin
  select value into v_to from public.app_private where key='notify_to';
  insert into public.notification_queue(request_id,request_no,recipient,type,idempotency_key)
    values (new.id,new.request_no,v_to,'admin_new_request',new.id||':admin') on conflict (idempotency_key) do nothing;
  v_email := substring(coalesce(new.payload->>'وسيلة تواصل معك (هاتف أو بريد)','') from '[A-Za-z0-9._%+-]{1,64}@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}');
  if v_email is not null and length(v_email) <= 120 then
    insert into public.notification_queue(request_id,request_no,recipient,type,idempotency_key)
      values (new.id,new.request_no,v_email,'submitter_confirmation',new.id||':confirm') on conflict (idempotency_key) do nothing;
  end if;
  -- best-effort immediate kick; the every-minute cron is the safety net. Never blocks the insert.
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
drop trigger if exists trg_enqueue_notifications on public.requests;
create trigger trg_enqueue_notifications after insert on public.requests for each row execute function public.enqueue_request_notifications();

-- worker RPCs (service role only)
create or replace function public.claim_notifications(p_limit int default 10) returns setof public.notification_queue
language plpgsql security definer set search_path=public as $$
begin
  return query
  with c as (
    select id from public.notification_queue
    where (status in ('pending','failed') and next_retry_at <= now())
       or (status='processing' and locked_until < now())
    order by created_at limit greatest(1,least(p_limit,50)) for update skip locked)
  update public.notification_queue q set status='processing', locked_until=now()+interval '2 minutes', last_attempt_at=now()
  from c where q.id=c.id returning q.*;
end $$;

create or replace function public.mark_notification(p_id uuid, p_ok boolean, p_error text default null, p_ms int default null) returns text
language plpgsql security definer set search_path=public as $$
declare q public.notification_queue; n int; backoff int[] := array[1,5,15,60,240];
begin
  select * into q from public.notification_queue where id=p_id for update;
  if not found then return 'missing'; end if;
  if q.status='sent' then return 'already_sent'; end if;      -- idempotent: never revert a confirmed send
  insert into public.notification_attempts(notification_id,ok,error,duration_ms) values (p_id,p_ok,left(p_error,500),p_ms);
  if p_ok then
    update public.notification_queue set status='sent', sent_at=now(), last_error=null, locked_until=null where id=p_id; return 'sent';
  end if;
  n := q.retry_count + 1;
  if n >= 5 then
    update public.notification_queue set status='dead_letter', retry_count=n, last_error=left(p_error,500), locked_until=null where id=p_id;
    insert into public.admin_alerts(kind,detail) values ('dead_letter', q.request_no||' ('||q.type||')');
    return 'dead_letter';
  end if;
  update public.notification_queue set status='failed', retry_count=n, last_error=left(p_error,500), locked_until=null,
    next_retry_at = now() + (backoff[n] * interval '1 minute') where id=p_id;
  return 'failed';
end $$;

-- SMTP unavailable: put back without burning a retry
create or replace function public.defer_notification(p_id uuid, p_minutes int default 2) returns void
language sql security definer set search_path=public as $$
  update public.notification_queue set status='pending', locked_until=null, next_retry_at=now()+(p_minutes*interval '1 minute')
  where id=p_id and status='processing' $$;

create or replace function public.report_health(p_component text, p_ok boolean, p_error text default null) returns text
language plpgsql security definer set search_path=public as $$
declare h public.service_health; n int; s text;
begin
  select * into h from public.service_health where component=p_component for update;
  if p_ok then
    -- the database cannot record its own outage; detect a silent gap (no successful probe for 25+ min) at recovery
    if p_component='database' and h.last_ok_at is not null and now()-h.last_ok_at > interval '25 minutes' then
      insert into public.admin_alerts(kind,detail) values ('recovered','database: no successful check between '||to_char(h.last_ok_at,'YYYY-MM-DD HH24:MI')||' and '||to_char(now(),'YYYY-MM-DD HH24:MI')||' UTC');
    end if;
    if h.state='connected' then
      update public.service_health set last_ok_at=now(), consecutive_failures=0, last_error=null where component=p_component; return 'connected';
    elsif h.state in ('degraded','unavailable') then
      update public.service_health set state='recovering', state_since=now(), last_ok_at=now(), consecutive_failures=0 where component=p_component; return 'recovering';
    else  -- recovering: second consecutive success closes the incident, ONE alert
      update public.service_health set state='connected', state_since=now(), last_ok_at=now(), last_error=null, incident_started_at=null where component=p_component;
      if h.incident_started_at is not null then
        insert into public.admin_alerts(kind,detail) values ('recovered', p_component||': '||to_char(h.incident_started_at,'YYYY-MM-DD HH24:MI')||' -> '||to_char(now(),'YYYY-MM-DD HH24:MI')||' UTC');
      end if;
      return 'connected';
    end if;
  end if;
  n := h.consecutive_failures + 1;
  s := case when n >= 3 then 'unavailable' else 'degraded' end;
  update public.service_health set consecutive_failures=n, last_fail_at=now(), last_error=left(p_error,300), state=s,
    state_since = case when h.state<>s then now() else h.state_since end,
    incident_started_at = coalesce(h.incident_started_at, now()) where component=p_component;
  return s;
end $$;

create or replace function public.take_admin_alerts() returns setof public.admin_alerts
language sql security definer set search_path=public as $$
  update public.admin_alerts set sent_at=now() where sent_at is null returning * $$;
create or replace function public.untake_admin_alerts(p_ids bigint[]) returns void
language sql security definer set search_path=public as $$ update public.admin_alerts set sent_at=null where id = any(p_ids) $$;

revoke all on function public.claim_notifications(int), public.mark_notification(uuid,boolean,text,int), public.defer_notification(uuid,int),
  public.report_health(text,boolean,text), public.take_admin_alerts(), public.untake_admin_alerts(bigint[]) from public, anon, authenticated;
grant execute on function public.claim_notifications(int), public.mark_notification(uuid,boolean,text,int), public.defer_notification(uuid,int),
  public.report_health(text,boolean,text), public.take_admin_alerts(), public.untake_admin_alerts(bigint[]) to service_role;

-- public: coarse mail state only (no details), used by the add form to choose its honest message
create or replace function public.public_mail_state() returns text language sql stable security definer set search_path=public as $$
  select state from public.service_health where component='mail' $$;
grant execute on function public.public_mail_state() to anon, authenticated;

-- admin RPCs: authorization enforced here, on the server
create or replace function public.admin_retry_notification(p_id uuid) returns text
language plpgsql security definer set search_path=public as $$
begin
  if not public.is_admin() then raise exception 'forbidden' using errcode='42501'; end if;
  update public.notification_queue set status='pending', retry_count=case when status='dead_letter' then 0 else retry_count end,
    next_retry_at=now(), locked_until=null where id=p_id and status in ('failed','dead_letter','pending');
  return case when found then 'queued' else 'not_retryable' end;
end $$;
create or replace function public.admin_requeue_pending() returns int
language plpgsql security definer set search_path=public as $$
declare n int;
begin
  if not public.is_admin() then raise exception 'forbidden' using errcode='42501'; end if;
  update public.notification_queue set next_retry_at=now() where status in ('pending','failed');
  get diagnostics n = row_count; return n;
end $$;
revoke all on function public.admin_retry_notification(uuid), public.admin_requeue_pending(), public.is_admin() from public, anon;
grant execute on function public.admin_retry_notification(uuid), public.admin_requeue_pending(), public.is_admin() to authenticated;

-- worker (service_role) must read the request row it notifies about
grant select on public.requests to service_role;
