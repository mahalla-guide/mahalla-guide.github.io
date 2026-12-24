-- 005: server-side required-field validation for submit_request.
-- The web form (data/forms.json + assets/js/form.js) enforces the same rules;
-- this migration makes them un-bypassable so incomplete or conflicting
-- requests (local-unit-only area, sector/specialty mismatch, missing phone
-- consent) never reach review and never stall publishing after approval.
-- Existing rows and the admin dashboard are untouched.
create or replace function public.submit_request(p_payload jsonb, p_source text DEFAULT 'web'::text) returns jsonb
language plpgsql security definer set search_path to 'public' as $function$
declare
  v_no text; v_name text; v_cat text; v_spec text; v_loc text;
  v_subs text[];
begin
  if p_payload is null or jsonb_typeof(p_payload) <> 'object' then raise exception 'invalid payload'; end if;
  if length(p_payload::text) > 12000 then raise exception 'payload too large'; end if;

  v_name := btrim(coalesce(p_payload->>'اسم النشاط',''));
  if length(v_name) < 2 or length(v_name) > 120 then raise exception 'اسم النشاط إلزامي'; end if;

  -- Sector must be one of the directory sectors; specialty must belong to it
  -- (Arabic subcategory names from data/categories/categories.json), or be
  -- «أخرى» with the free-text specialty filled in.
  v_cat := btrim(coalesce(p_payload->>'القطاع',''));
  v_spec := btrim(coalesce(p_payload->>'التخصص',''));
  v_subs := case v_cat
    when 'trade-shopping' then array['الملابس','الأحذية','المفروشات','الأجهزة الكهربائية','الإلكترونيات','الهواتف','الكمبيوتر','السوبر ماركت','البقالة','الأدوات المنزلية','محلات الذهب والمجوهرات','مستلزمات الأطفال','قطع غيار السيارات']
    when 'food-restaurants' then array['المطاعم','المطاعم الشعبية','الوجبات السريعة','الكافيهات','المخابز','الحلويات','محلات اللحوم','محلات الأسماك','الخضروات والفواكه']
    when 'health-medical' then array['المستشفيات','العيادات','الأطباء','مراكز الأشعة','معامل التحاليل','الصيدليات','العلاج الطبيعي','مراكز الأسنان','المستلزمات الطبية']
    when 'education' then array['المدارس الحكومية','المدارس الخاصة','المعاهد','الحضانات','مراكز الدروس','مراكز التدريب','المكتبات','الأنشطة التعليمية']
    when 'professional-services' then array['المحامون','المحاسبون','المهندسون','المكاتب الاستشارية','مكاتب الخدمات الحكومية','مراكز الطباعة','الترجمة','خدمات الكمبيوتر']
    when 'maintenance-crafts' then array['السباكة','الكهرباء','النجارة','الحدادة','صيانة الأجهزة','صيانة السيارات','التكييف','الدهانات','المقاولات','التشطيبات']
    when 'automotive-transport' then array['معارض السيارات','مراكز الصيانة','قطع الغيار','الإطارات','مراكز الغسيل','خدمات النقل','المواقف','خدمات التوصيل']
    when 'financial-services' then array['البنوك','الصرافة','ماكينات ATM','التأمين','الخدمات المحاسبية']
    when 'public-services' then array['المصالح الحكومية','مكاتب البريد','مراكز الشباب','الجمعيات الأهلية','دور العبادة','المكتبات العامة','مراكز الخدمات المجتمعية']
    when 'events-entertainment' then array['قاعات الأفراح','الاستراحات','الحدائق','الأندية','الملاعب','أماكن الترفيه','التصوير','تنظيم المناسبات']
    when 'textiles-fabrics' then array['مصانع الغزل والنسيج','محلات الأقمشة','التفصيل والخياطة','المفروشات والملابس الجاهزة بالجملة']
    when 'agriculture-livestock' then array['مستلزمات الزراعة والأسمدة','البيطرة والأدوية البيطرية','محلات الأعلاف','معدات الري']
    when 'industry-factories' then array['الغزل والنسيج والمنسوجات','الملابس الجاهزة','المفروشات والوبريات','الصباغة والطباعة والتجهيز','البلاستيك والتعبئة','التصنيع الغذائي','المعادن والماكينات','الأخشاب والأثاث','تصنيع آخر (النشاط غير محدد)']
    else null end;
  if v_subs is null then raise exception 'القطاع إلزامي ويجب أن يكون من قطاعات الدليل'; end if;
  if v_spec = '' then raise exception 'التخصص إلزامي'; end if;
  if v_spec = 'أخرى' then
    if length(btrim(coalesce(p_payload->>'اكتب التخصص',''))) < 2 then
      raise exception 'اكتب التخصص لأنك اخترت أخرى'; end if;
  elsif not (v_spec = any(v_subs)) then
    raise exception 'التخصص لا يناسب القطاع المختار'; end if;

  -- Publishable area only: the city or a specific village. Local-unit-only
  -- (u###) and «other» are rejected here instead of stalling after approval.
  v_loc := btrim(coalesce(p_payload->>'المنطقة',''));
  if v_loc <> 'city-mahalla' and not (v_loc = any(array['v001','v002','v003','v004','v005','v006','v007','v008','v009','v010','v011','v012','v013','v014','v015','v016','v017','v018','v019','v021','v022','v023','v024','v025','v026','v027','v028','v029','v030','v032','v033','v034','v035','v036','v037','v038','v039','v040','v041','v042','v045','v047','v048','v049','v050','v051','v052','v053','v054','v055','v056','v057','v058','v059','v060','v061','v062','v063'])) then
    raise exception 'المنطقة إلزامية: اختر مدينة المحلة الكبرى أو قرية محددة'; end if;

  if length(btrim(coalesce(p_payload->>'العنوان بالتفصيل',''))) < 5 then
    raise exception 'العنوان بالتفصيل إلزامي'; end if;
  if length(btrim(coalesce(p_payload->>'وصف مختصر للنشاط',''))) < 20 then
    raise exception 'وصف مختصر للنشاط إلزامي (20 حرفاً على الأقل)'; end if;

  -- Business phone is required for review; publishing it needs an explicit
  -- yes/no choice with no default.
  if btrim(coalesce(p_payload->>'رقم هاتف النشاط','')) !~ '^\+?[0-9][0-9 \-()]{6,19}$' then
    raise exception 'رقم هاتف النشاط إلزامي ويجب أن يكون صحيحاً'; end if;
  if coalesce(p_payload->>'موافقة نشر رقم الهاتف','') not in ('نعم','لا') then
    raise exception 'موافقة نشر رقم الهاتف إلزامية: اختر نعم أو لا'; end if;

  if length(btrim(coalesce(p_payload->>'اسمك',''))) < 2 then
    raise exception 'اسم مقدم الطلب إلزامي'; end if;
  if btrim(coalesce(p_payload->>'وسيلة تواصل معك (هاتف أو بريد)','')) !~
       '^([^@[:space:]]+@[^@[:space:]]+\.[^@[:space:]]{2,}|\+?[0-9][0-9 \-()]{6,19})$' then
    raise exception 'وسيلة تواصل صحيحة (هاتف أو بريد) إلزامية للمراجعة'; end if;

  if coalesce(p_payload->>'أقر بأن البيانات صحيحة، وأعلم أنها لا تُنشر قبل مراجعتها واعتمادها','') = '' then
    raise exception 'consent required'; end if;
  if (select count(*) from public.requests where created_at > now() - interval '1 hour') >= 100 then
    raise exception 'too many requests, try later'; end if;

  v_no := p_payload->>'رقم الطلب';
  -- idempotent retry: same request number AND same payload = the same request, never a duplicate
  if v_no is not null and exists (select 1 from public.requests where request_no = v_no and payload = p_payload) then
    return jsonb_build_object('ok', true, 'request_no', v_no, 'duplicate', true,
      'mail', coalesce((select state from public.service_health where component='mail'),'connected'));
  end if;
  if v_no is null or v_no !~ '^MG-[0-9]{8}-[A-Z0-9]{5}$'
     or exists (select 1 from public.requests where request_no = v_no) then
    v_no := 'MG-' || to_char(now(),'YYYYMMDD') || '-' || upper(substr(md5(random()::text),1,5));
  end if;
  insert into public.requests(request_no, business_name, payload, source)
  values (v_no, v_name, p_payload, left(coalesce(p_source,'web'),60));
  return jsonb_build_object('ok', true, 'request_no', v_no,
    'mail', coalesce((select state from public.service_health where component='mail'),'connected'));
end $function$;
