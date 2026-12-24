-- 010: admin-added villages/hamlets (قرية/عزبة) from the dashboard.
--
-- Static villages live in data/geography/villages.json (58 records,
-- ids v001..v063 with gaps). Admin-added places live here with ids in
-- the reserved v1001+ range (sequence), so they can never collide with
-- static ids. The publish bridge merges active rows into villages.json
-- (marked source_admin) before page builds; the public add form and
-- admin lists merge them dynamically; submit_request/import_requests
-- accept them via is_publishable_area(). Safe to re-run.

create sequence if not exists public.admin_village_seq start with 1001;

create table if not exists public.admin_villages (
  id text primary key default ('v' || nextval('public.admin_village_seq')::text),
  name_ar text not null check (length(btrim(name_ar)) >= 2),
  type text not null default 'village' check (type in ('village','hamlet')),
  local_unit_id text,
  local_unit_name text,
  parent_village_id text,
  lat double precision check (lat is null or (lat between 29 and 32)),
  lon double precision check (lon is null or (lon between 30 and 33)),
  is_active boolean not null default true,
  created_by text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
alter table public.admin_villages enable row level security;

-- Public form needs the active list; every admin role reads all rows;
-- only owner/editor write.
drop policy if exists admin_villages_read on public.admin_villages;
create policy admin_villages_read on public.admin_villages
  for select using (is_active or public.has_role(array['owner','editor','reviewer','viewer']));
drop policy if exists admin_villages_write on public.admin_villages;
create policy admin_villages_write on public.admin_villages
  for all using (public.has_role(array['owner','editor']))
  with check (public.has_role(array['owner','editor']));
revoke all on public.admin_villages from anon;
grant select on public.admin_villages to anon;
grant select, insert, update, delete on public.admin_villages
  to authenticated, service_role;
grant usage, select on sequence public.admin_village_seq to authenticated, service_role;

-- Publishable area: city, a static village id, or an active admin village.
create or replace function public.is_publishable_area(p_loc text)
returns boolean language sql stable security definer set search_path = public as $$
  select p_loc = 'city-mahalla'
      or p_loc = any(array['v001','v002','v003','v004','v005','v006','v007','v008','v009','v010','v011','v012','v013','v014','v015','v016','v017','v018','v019','v021','v022','v023','v024','v025','v026','v027','v028','v029','v030','v032','v033','v034','v035','v036','v037','v038','v039','v040','v041','v042','v045','v047','v048','v049','v050','v051','v052','v053','v054','v055','v056','v057','v058','v059','v060','v061','v062','v063'])
      or exists (select 1 from public.admin_villages
                 where id = p_loc and is_active)
$$;
revoke all on function public.is_publishable_area(text) from public;
grant execute on function public.is_publishable_area(text)
  to anon, authenticated, service_role;

-- submit_request / import_requests recreated from migrations 005/009 with
-- only the area check routed through is_publishable_area() above.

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
  if not public.is_publishable_area(v_loc) then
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

create or replace function public.import_requests(p_rows jsonb, p_batch text)
returns jsonb
language plpgsql security definer set search_path = public as $$
declare
  v_email text := coalesce(auth.jwt()->>'email','');
  v_batch text := left(coalesce(nullif(btrim(p_batch),''), 'IMP-' || to_char(now(),'YYYYMMDDHH24MISS')), 60);
  v_row jsonb; v_i int := 0; v_results jsonb := '[]'::jsonb;
  v_name text; v_cat text; v_spec text; v_loc text; v_subs text[];
  v_no text; v_err text; v_payload jsonb;
  v_seen_names text[] := '{}'; v_seen_phones text[] := '{}';
begin
  if not public.has_role(array['owner','editor']) then
    raise exception 'forbidden: import is owner/editor only' using errcode = '42501';
  end if;
  if p_rows is null or jsonb_typeof(p_rows) <> 'array' then
    raise exception 'invalid rows';
  end if;
  if jsonb_array_length(p_rows) = 0 or jsonb_array_length(p_rows) > 500 then
    raise exception 'rows must be 1..500';
  end if;

  for v_row in select value from jsonb_array_elements(p_rows) loop
    v_i := v_i + 1; v_err := null;
    v_name := btrim(coalesce(v_row->>'اسم النشاط',''));
    v_cat  := btrim(coalesce(v_row->>'القطاع',''));
    v_spec := btrim(coalesce(v_row->>'التخصص',''));
    v_loc  := btrim(coalesce(v_row->>'المنطقة',''));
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

    if length(v_name) < 2 or length(v_name) > 120 or v_name ~ '[<>]' then
      v_err := 'اسم النشاط إلزامي وبلا رموز';
    elsif v_subs is null then
      v_err := 'القطاع إلزامي ويجب أن يكون من قطاعات الدليل';
    elsif v_spec = '' then
      v_err := 'التخصص إلزامي';
    elsif v_spec = 'أخرى' and length(btrim(coalesce(v_row->>'اكتب التخصص',''))) < 2 then
      v_err := 'اكتب التخصص لأنك اخترت أخرى';
    elsif v_spec <> 'أخرى' and not (v_spec = any(v_subs)) then
      v_err := 'التخصص لا يناسب القطاع المختار';
    elsif not public.is_publishable_area(v_loc) then
      v_err := 'المنطقة إلزامية: مدينة المحلة الكبرى أو قرية محددة';
    elsif length(btrim(coalesce(v_row->>'العنوان بالتفصيل',''))) < 5 then
      v_err := 'العنوان بالتفصيل إلزامي';
    elsif length(btrim(coalesce(v_row->>'وصف مختصر للنشاط',''))) < 20 then
      v_err := 'وصف مختصر إلزامي (20 حرفاً على الأقل)';
    elsif btrim(coalesce(v_row->>'رقم هاتف النشاط','')) !~ '^\+?[0-9][0-9 \-()]{6,19}$'
       or length(public.import_phone_key(v_row->>'رقم هاتف النشاط')) not between 9 and 12 then
      v_err := 'رقم هاتف النشاط إلزامي ويجب أن يكون صحيحاً';
    elsif coalesce(v_row->>'موافقة نشر رقم الهاتف','') not in ('نعم','لا') then
      v_err := 'موافقة نشر الهاتف إلزامية: نعم أو لا';
    elsif coalesce(v_row->>'الموقع أو صفحة فيسبوك','') <> ''
       and btrim(v_row->>'الموقع أو صفحة فيسبوك') !~ '^https?://[^\s]+\.[^\s]+$' then
      v_err := 'الموقع أو فيسبوك يجب أن يكون رابطاً كاملاً';
    elsif length(btrim(coalesce(v_row->>'مصدر البيانات',''))) < 3 then
      v_err := 'مصدر البيانات إلزامي';
    elsif public.import_norm_name(v_name) = any(v_seen_names) then
      v_err := 'مكرر داخل دفعة الاستيراد (الاسم)';
    elsif public.import_phone_key(v_row->>'رقم هاتف النشاط') = any(v_seen_phones) then
      v_err := 'مكرر داخل دفعة الاستيراد (الهاتف)';
    elsif exists (select 1 from public.requests r
                  where public.import_norm_name(coalesce(r.business_name, r.payload->>'اسم النشاط'))
                        = public.import_norm_name(v_name)) then
      v_err := 'تكرار: اسم مطابق لطلب قائم';
    elsif exists (select 1 from public.requests r
                  where public.import_phone_key(coalesce(r.payload->>'رقم هاتف النشاط', r.payload->>'رقم الهاتف'))
                        = public.import_phone_key(v_row->>'رقم هاتف النشاط')
                    and public.import_phone_key(v_row->>'رقم هاتف النشاط') <> '') then
      v_err := 'تكرار: رقم هاتف مطابق لطلب قائم';
    end if;

    if v_err is not null then
      v_results := v_results || jsonb_build_object(
        'index', v_i, 'name', v_name, 'ok', false, 'error', v_err);
      continue;
    end if;

    v_seen_names := v_seen_names || public.import_norm_name(v_name);
    v_seen_phones := v_seen_phones || public.import_phone_key(v_row->>'رقم هاتف النشاط');
    v_payload := v_row || jsonb_build_object(
      'اسم مقدم الطلب', 'استيراد إكسل — ' || v_email,
      'وسيلة تواصل معك (هاتف أو بريد)', v_email,
      'رقم دفعة الاستيراد', v_batch,
      'تاريخ الاستيراد', to_char(now(), 'YYYY-MM-DD'));
    loop
      v_no := 'MG-' || to_char(now(),'YYYYMMDD') || '-' || upper(substr(md5(random()::text),1,5));
      exit when not exists (select 1 from public.requests where request_no = v_no);
    end loop;
    insert into public.requests(request_no, business_name, status, payload, source)
    values (v_no, v_name, 'جديد', v_payload, 'excel_import');
    v_results := v_results || jsonb_build_object(
      'index', v_i, 'name', v_name, 'ok', true, 'request_no', v_no);
  end loop;

  return jsonb_build_object('ok', true, 'batch', v_batch,
    'inserted', (select count(*) from jsonb_array_elements(v_results) e where (e->>'ok')::boolean),
    'results', v_results);
end $$;

revoke all on function public.import_requests(jsonb, text) from public, anon;
grant execute on function public.import_requests(jsonb, text)
  to authenticated, service_role;

notify pgrst, 'reload schema';
