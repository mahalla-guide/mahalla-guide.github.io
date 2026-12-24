-- 009: Excel import of businesses from the admin dashboard («استيراد الأنشطة»).
--
-- Owner/editor upload a filled template; the dashboard previews and flags
-- errors/duplicates, then sends only the chosen valid rows here. This RPC
-- is the integrity gate: it re-validates every row with the same mandatory
-- rules as submit_request (migration 005) plus a mandatory data source,
-- rejects duplicates against existing requests (any status, normalized
-- name or phone) and within the batch, and inserts survivors as requests
-- with status جديد and source 'excel_import' — never direct publishing.
-- Yusuf still reviews/approves each one; approval goes through the usual
-- publish bridge. Duplicate-vs-published-directory is checked in the
-- dashboard preview (records.json) and again by the bridge at publish time.
-- Safe to re-run. Requires migration 008 (has_role).

-- Normalization helpers mirroring admin/import-core.mjs + publish_bridge.py.
create or replace function public.import_norm_name(s text) returns text
language sql immutable as $$
  select regexp_replace(
    translate(lower(coalesce(s,'')),
      'أإآىةؤئ', 'ااايهوي'),
    '[\s\-_،,./()]+', '', 'g') $$;

create or replace function public.import_phone_key(s text) returns text
language sql immutable as $$
  select ltrim(
    case
      when d like '0020%' then substr(d, 5)
      when d like '20%' and length(d) > 10 then substr(d, 3)
      else d
    end, '0')
  from (select regexp_replace(coalesce(s,''), '\D', '', 'g') as d) t $$;

revoke all on function public.import_norm_name(text),
  public.import_phone_key(text) from public, anon;
grant execute on function public.import_norm_name(text),
  public.import_phone_key(text) to authenticated, service_role;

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
    elsif v_loc <> 'city-mahalla' and not (v_loc = any(array['v001','v002','v003','v004','v005','v006','v007','v008','v009','v010','v011','v012','v013','v014','v015','v016','v017','v018','v019','v021','v022','v023','v024','v025','v026','v027','v028','v029','v030','v032','v033','v034','v035','v036','v037','v038','v039','v040','v041','v042','v045','v047','v048','v049','v050','v051','v052','v053','v054','v055','v056','v057','v058','v059','v060','v061','v062','v063'])) then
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
