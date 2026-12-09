-- needs pg_cron (enable in Dashboard > Database > Extensions). Safe to re-run.
create extension if not exists pg_cron;
select cron.unschedule(jobid) from cron.job where jobname in ('mg-process-queue','mg-probe');
-- every minute, only if something is due (no wasted Edge invocations)
select cron.schedule('mg-process-queue','* * * * *', $$
  select net.http_post(url:=(select value from public.app_private where key='fn_url'),
   headers:=jsonb_build_object('Content-Type','application/json','Authorization','Bearer '||(select value from public.app_private where key='anon_key'),'x-hook-secret',(select value from public.app_private where key='hook_secret')),
   body:='{"mode":"kick"}'::jsonb, timeout_milliseconds:=5000)
  where exists (select 1 from public.notification_queue where (status in ('pending','failed') and next_retry_at<=now()) or (status='processing' and locked_until<now())) $$);
-- every 10 minutes: probe database + SMTP and record health
select cron.schedule('mg-probe','*/10 * * * *', $$
  select net.http_post(url:=(select value from public.app_private where key='fn_url'),
   headers:=jsonb_build_object('Content-Type','application/json','Authorization','Bearer '||(select value from public.app_private where key='anon_key'),'x-hook-secret',(select value from public.app_private where key='hook_secret')),
   body:='{"mode":"probe"}'::jsonb, timeout_milliseconds:=5000) $$);
