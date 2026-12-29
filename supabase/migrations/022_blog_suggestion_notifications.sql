-- 022: email the admin when a visitor suggests a blog article, exactly like
-- a resident activity request: one admin_new_request-style notice per
-- suggestion through the same notification queue + process-queue worker,
-- to the same notify_to inbox (info@daleelelmahalla.com).
--
-- Reuses the schema-adaptive helpers from 015 (notification_queue_table,
-- notification_queue_column, app_private_value, enqueue_notification_row).
-- The suggestion id travels in request_no as 'blog:<uuid>' because
-- notification_queue.request_id references public.requests and the live
-- queue has no payload column. Additive/idempotent: safe to re-run.
-- A notification failure never blocks the visitor's suggestion.

-- Allow the new type: drop whichever check constraint currently restricts
-- the type/kind column, then re-add one covering required types plus any
-- type values already present live (same approach as 015).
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
    || '''submitter_confirmation'',''admin_bulk_summary'','
    || '''admin_blog_suggestion''])) s',
    v_type_col, v_table, v_type_col)
    into v_values;
  execute format(
    'alter table public.%I add constraint notification_queue_type_check '
    || 'check (%I in (%s))', v_table, v_type_col, v_values);
exception when duplicate_object then null;
end $$;

create or replace function public.enqueue_blog_suggestion_notification()
returns trigger
language plpgsql security definer set search_path=public,extensions as $$
declare
  v_to text; v_url text; v_sec text; v_anon text;
begin
  v_to := coalesce(nullif(public.app_private_value('notify_to'),''),
                   'info@daleelelmahalla.com');
  begin
    perform public.enqueue_notification_row(
      jsonb_build_object('request_no', 'blog:'||new.id::text,
                         'source', 'blog_suggestion'),
      v_to, 'admin_blog_suggestion', new.id::text||':blog-admin', 0);
  exception when others then
    raise warning 'enqueue_blog_suggestion_notification: %', sqlerrm;
  end;
  -- Best-effort immediate kick; the every-minute cron is the safety net.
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
revoke all on function public.enqueue_blog_suggestion_notification()
  from public, anon, authenticated;

drop trigger if exists trg_enqueue_blog_suggestion_notification
  on public.blog_suggestions;
create trigger trg_enqueue_blog_suggestion_notification
  after insert on public.blog_suggestions
  for each row execute function public.enqueue_blog_suggestion_notification();

notify pgrst, 'reload schema';
