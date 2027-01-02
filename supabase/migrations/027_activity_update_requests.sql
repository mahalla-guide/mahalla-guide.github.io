-- 027: owner data-completion requests linked to an existing activity.
-- Yusuf, 2027-01-02: the «بياناتك ناقصة؟ كملها» button opens a form tied
-- to the activity code instead of email, so a completion can never create
-- a duplicate activity. The request lands in public.requests with
-- payload «نوع الطلب» = 'تكملة بيانات نشاط' and «كود النشاط» set, status
-- جديد, for admin review. Nothing publishes automatically: the publish
-- bridge holds this type (scripts/publish_bridge.py) and the admin applies
-- accepted data to the existing record. Safe to re-run.
create or replace function public.submit_activity_update(p_payload jsonb)
returns jsonb
language plpgsql security definer set search_path to 'public' as $function$
declare
  v_no text; v_code text; v_name text; v_sender text; v_contact text;
  v_hours text; v_desc text; v_img text; v_existing text;
begin
  if p_payload is null or jsonb_typeof(p_payload) <> 'object' then
    raise exception 'invalid payload'; end if;
  if length(p_payload::text) > 12000 then raise exception 'payload too large'; end if;

  v_code := btrim(coalesce(p_payload->>'كود النشاط',''));
  if v_code !~ '^b[0-9]{5}$' then raise exception 'كود النشاط غير صحيح'; end if;
  v_name := btrim(coalesce(p_payload->>'اسم النشاط',''));
  if length(v_name) < 2 or length(v_name) > 120 then
    raise exception 'اسم النشاط إلزامي'; end if;
  v_sender := btrim(coalesce(p_payload->>'اسمك',''));
  if length(v_sender) < 2 then raise exception 'اسم مقدم الطلب إلزامي'; end if;
  v_contact := btrim(coalesce(p_payload->>'وسيلة تواصل معك (هاتف أو بريد)',''));
  if v_contact !~ '^([^@[:space:]]+@[^@[:space:]]+\.[^@[:space:]]{2,}|\+?[0-9][0-9 \-()]{6,19})$' then
    raise exception 'وسيلة تواصل صحيحة (هاتف أو بريد) إلزامية للمراجعة'; end if;

  v_hours := btrim(coalesce(p_payload->>'مواعيد العمل',''));
  v_desc  := btrim(coalesce(p_payload->>'وصف أو تصحيحات',''));
  v_img   := btrim(coalesce(p_payload->>'رابط صورة أو منيو',''));
  if length(v_hours) > 300 or length(v_desc) > 3000 then
    raise exception 'النص أطول من المسموح'; end if;
  if v_img <> '' and v_img !~ '^https?://[^[:space:]]+\.[^[:space:]]{2,}$' then
    raise exception 'رابط الصورة أو المنيو يجب أن يبدأ بـ http'; end if;
  if v_hours = '' and v_desc = '' and v_img = '' then
    raise exception 'اكتب مواعيد العمل أو وصفاً/تصحيحاً أو رابط صورة/منيو'; end if;
  if coalesce(p_payload->>'أقر بأن لي صلة بهذا النشاط وأن البيانات صحيحة، وأعلم أنها لا تُنشر قبل مراجعتها','') = '' then
    raise exception 'consent required'; end if;
  if (select count(*) from public.requests
       where created_at > now() - interval '1 hour') >= 100 then
    raise exception 'too many requests, try later'; end if;

  -- Exact duplicate of a still-pending completion for the same activity
  -- from the same contact: return the existing request, never a second row.
  select request_no into v_existing from public.requests
   where status in ('جديد','قيد المراجعة','يحتاج استكمال')
     and payload->>'نوع الطلب' = 'تكملة بيانات نشاط'
     and payload->>'كود النشاط' = v_code
     and payload->>'وسيلة تواصل معك (هاتف أو بريد)' = v_contact
     and coalesce(payload->>'مواعيد العمل','') = v_hours
     and coalesce(payload->>'وصف أو تصحيحات','') = v_desc
     and coalesce(payload->>'رابط صورة أو منيو','') = v_img
   order by created_at limit 1;
  if v_existing is not null then
    return jsonb_build_object('ok', true, 'request_no', v_existing,
      'duplicate', true,
      'mail', coalesce((select state from public.service_health
                         where component='mail'),'connected'));
  end if;

  v_no := p_payload->>'رقم الطلب';
  if v_no is not null and exists (select 1 from public.requests
       where request_no = v_no and payload = p_payload) then
    return jsonb_build_object('ok', true, 'request_no', v_no, 'duplicate', true,
      'mail', coalesce((select state from public.service_health
                         where component='mail'),'connected'));
  end if;
  if v_no is null or v_no !~ '^MG-[0-9]{8}-[A-Z0-9]{5}$'
     or exists (select 1 from public.requests where request_no = v_no) then
    v_no := 'MG-' || to_char(now(),'YYYYMMDD') || '-'
            || upper(substr(md5(random()::text),1,5));
  end if;
  insert into public.requests(request_no, business_name, payload, source)
  values (v_no, v_name,
          p_payload || jsonb_build_object(
            'نوع الطلب','تكملة بيانات نشاط','كود النشاط',v_code),
          'activity-update-form');
  return jsonb_build_object('ok', true, 'request_no', v_no,
    'mail', coalesce((select state from public.service_health
                       where component='mail'),'connected'));
end;
$function$;
revoke all on function public.submit_activity_update(jsonb) from public;
grant execute on function public.submit_activity_update(jsonb)
  to anon, authenticated, service_role;
