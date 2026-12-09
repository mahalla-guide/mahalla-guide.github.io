-- same inputs and same validation as the current function; only the return value gains "mail" (coarse state)
create or replace function public.submit_request(p_payload jsonb, p_source text DEFAULT 'web'::text) returns jsonb
language plpgsql security definer set search_path to 'public' as $function$
declare v_no text; v_name text; begin
  if p_payload is null or jsonb_typeof(p_payload) <> 'object' then raise exception 'invalid payload'; end if;
  if length(p_payload::text) > 12000 then raise exception 'payload too large'; end if;
  v_name := btrim(coalesce(p_payload->>'اسم النشاط',''));
  if length(v_name) < 2 or length(v_name) > 120 then raise exception 'invalid name'; end if;
  if coalesce(p_payload->>'أقر بأن البيانات صحيحة، وأعلم أنها لا تُنشر قبل مراجعتها واعتمادها','') = '' then raise exception 'consent required'; end if;
  if (select count(*) from public.requests where created_at > now() - interval '1 hour') >= 100 then raise exception 'too many requests, try later'; end if;
  v_no := p_payload->>'رقم الطلب';
  -- idempotent retry: same request number AND same payload = the same request, never a duplicate
  if v_no is not null and exists (select 1 from public.requests where request_no = v_no and payload = p_payload) then
    return jsonb_build_object('ok', true, 'request_no', v_no, 'duplicate', true, 'mail', coalesce((select state from public.service_health where component='mail'),'connected'));
  end if;
  if v_no is null or v_no !~ '^MG-[0-9]{8}-[A-Z0-9]{5}$' or exists (select 1 from public.requests where request_no = v_no) then
    v_no := 'MG-' || to_char(now(),'YYYYMMDD') || '-' || upper(substr(md5(random()::text),1,5)); end if;
  insert into public.requests(request_no, business_name, payload, source) values (v_no, v_name, p_payload, left(coalesce(p_source,'web'),60));
  return jsonb_build_object('ok', true, 'request_no', v_no, 'mail', coalesce((select state from public.service_health where component='mail'),'connected'));
end $function$;
