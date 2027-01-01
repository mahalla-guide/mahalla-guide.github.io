-- 025 (supersedes 013): import_requests normalization + facebook-only.
-- Re-applying this file also repairs live drift from 013.
-- Original 013 header: admin Excel import allows phone OR business Facebook page
-- (Yusuf, 2026-12-28). Public submission form unchanged (phone mandatory).
-- Consent required only when a phone is present; duplicate Facebook links
-- are rejected within the batch and against existing requests.
-- The admin RPC signature is import_requests(p_rows jsonb, p_batch text),
-- matching admin/admin.js. Drop the legacy one-argument overload so a
-- reproduced database cannot resolve imports to the old phone-required RPC.

create or replace function public.import_facebook_key(s text) returns text
language sql immutable as $$
  select case
    when m is null then ''
    when p in ('', 'deltawynet') then ''
    else 'facebook.com/' || p end
  from (select (regexp_match(lower(btrim(coalesce(s,''))),
      '^(?:https?://)?(?:[a-z]{2}-[a-z]{2}\.|www\.|m\.)?facebook\.com/(.+)$'))[1] as m) t,
       lateral (select rtrim(regexp_replace(coalesce(m,''), '[?#].*$', ''), '/') as p) u $$;

revoke all on function public.import_facebook_key(text) from public, anon;
grant execute on function public.import_facebook_key(text) to authenticated, service_role;

create or replace function public.import_requests(p_rows jsonb, p_batch text)
returns jsonb
language plpgsql security definer set search_path = public as $$
declare
  v_email text := coalesce(auth.jwt()->>'email','');
  v_batch text := left(coalesce(nullif(btrim(p_batch),''), 'IMP-' || to_char(now(),'YYYYMMDDHH24MISS')), 60);
  v_row jsonb; v_i int := 0; v_results jsonb := '[]'::jsonb;
  v_name text; v_cat text; v_spec text; v_loc text; v_subs text[];
  v_no text; v_err text; v_payload jsonb;
  v_seen_names text[] := '{}'; v_seen_phones text[] := '{}'; v_seen_fb text[] := '{}';
  v_phone text; v_fb text; v_phone_ok boolean;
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
    -- Admin sends each chosen row's payload (Arabic keys, exactly as
    -- migration 009). Accept that flat payload, and also unwrap a
    -- {rowNum, payload:{...}} wrapper if one is ever sent, so the
    -- Arabic keys below are always read from the payload itself.
    if jsonb_typeof(v_row->'payload') = 'object' then
      v_row := v_row->'payload';
    end if;

    -- 025 normalization: accept template labels/variant keys from any caller,
    -- store ONLY canonical payload (sector slug, area id, canonical keys).
    v_row := (v_row - 'وصف مختصر' - 'موافقة نشر الهاتف' - 'الموقع أو فيسبوك' - 'ملاحظات')
      || jsonb_strip_nulls(jsonb_build_object(
        'وصف مختصر للنشاط', coalesce(v_row->>'وصف مختصر للنشاط', v_row->>'وصف مختصر'),
        'موافقة نشر رقم الهاتف', coalesce(v_row->>'موافقة نشر رقم الهاتف', v_row->>'موافقة نشر الهاتف'),
        'الموقع أو صفحة فيسبوك', coalesce(v_row->>'الموقع أو صفحة فيسبوك', v_row->>'الموقع أو فيسبوك'),
        'ملاحظات الاستيراد', coalesce(v_row->>'ملاحظات الاستيراد', v_row->>'ملاحظات'),
        'القطاع', case btrim(coalesce(v_row->>'القطاع',''))
          when 'التجارة والتسوق' then 'trade-shopping'
          when 'المطاعم والأغذية' then 'food-restaurants'
          when 'الصحة والطب' then 'health-medical'
          when 'التعليم' then 'education'
          when 'الخدمات المهنية' then 'professional-services'
          when 'الصيانة والحرف' then 'maintenance-crafts'
          when 'السيارات والمواصلات' then 'automotive-transport'
          when 'الخدمات المالية' then 'financial-services'
          when 'الخدمات العامة' then 'public-services'
          when 'المناسبات والترفيه' then 'events-entertainment'
          when 'الغزل والنسيج والمنسوجات' then 'textiles-fabrics'
          when 'الزراعة والثروة الحيوانية' then 'agriculture-livestock'
          when 'مصانع المحلة الكبرى' then 'industry-factories'
          else btrim(coalesce(v_row->>'القطاع','')) end,
        'المنطقة', case btrim(coalesce(v_row->>'المنطقة',''))
          when 'مدينة المحلة الكبرى' then 'city-mahalla'
          when 'المحلة الكبرى' then 'city-mahalla'
          when 'المدينة' then 'city-mahalla'
          else btrim(coalesce(v_row->>'المنطقة','')) end));
    v_name := btrim(coalesce(v_row->>'اسم النشاط',''));
    v_cat  := btrim(coalesce(v_row->>'القطاع',''));
    v_spec := btrim(coalesce(v_row->>'التخصص',''));
    v_loc  := btrim(coalesce(v_row->>'المنطقة',''));
    v_phone := btrim(coalesce(v_row->>'رقم هاتف النشاط',''));
    v_fb := public.import_facebook_key(v_row->>'الموقع أو صفحة فيسبوك');
    v_phone_ok := v_phone ~ '^\+?[0-9][0-9 \-()]{6,19}$'
      and length(public.import_phone_key(v_phone)) between 9 and 12;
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
    elsif v_phone <> '' and not v_phone_ok then
      v_err := 'رقم هاتف النشاط يجب أن يكون صحيحاً';
    elsif not v_phone_ok and v_fb = '' then
      v_err := 'يلزم رقم هاتف صحيح أو صفحة فيسبوك خاصة بالنشاط';
    elsif v_phone_ok and coalesce(v_row->>'موافقة نشر رقم الهاتف','') not in ('نعم','لا') then
      v_err := 'موافقة نشر الهاتف إلزامية عند وجود هاتف: نعم أو لا';
    elsif coalesce(v_row->>'الموقع أو صفحة فيسبوك','') <> ''
       and btrim(v_row->>'الموقع أو صفحة فيسبوك') !~ '^https?://[^\s]+\.[^\s]+$' then
      v_err := 'الموقع أو فيسبوك يجب أن يكون رابطاً كاملاً';
    elsif length(btrim(coalesce(v_row->>'مصدر البيانات',''))) < 3 then
      v_err := 'مصدر البيانات إلزامي';
    elsif public.import_norm_name(v_name) = any(v_seen_names) then
      v_err := 'مكرر داخل دفعة الاستيراد (الاسم)';
    elsif v_phone_ok and public.import_phone_key(v_phone) = any(v_seen_phones) then
      v_err := 'مكرر داخل دفعة الاستيراد (الهاتف)';
    elsif v_fb <> '' and v_fb = any(v_seen_fb) then
      v_err := 'مكرر داخل دفعة الاستيراد (فيسبوك)';
    elsif exists (select 1 from public.requests r
                  where public.import_norm_name(coalesce(r.business_name, r.payload->>'اسم النشاط'))
                        = public.import_norm_name(v_name)) then
      v_err := 'تكرار: اسم مطابق لطلب قائم';
    elsif exists (select 1 from public.requests r
                  where public.import_phone_key(coalesce(r.payload->>'رقم هاتف النشاط', r.payload->>'رقم الهاتف'))
                        = public.import_phone_key(v_phone)
                    and v_phone_ok) then
      v_err := 'تكرار: رقم هاتف مطابق لطلب قائم';
    elsif v_fb <> '' and exists (select 1 from public.requests r
                  where public.import_facebook_key(r.payload->>'الموقع أو صفحة فيسبوك') = v_fb) then
      v_err := 'تكرار: صفحة فيسبوك مطابقة لطلب قائم';
    end if;

    if v_err is not null then
      v_results := v_results || jsonb_build_object(
        'index', v_i, 'name', v_name, 'ok', false, 'error', v_err);
      continue;
    end if;

    v_seen_names := v_seen_names || public.import_norm_name(v_name);
    if v_phone_ok then v_seen_phones := v_seen_phones || public.import_phone_key(v_phone); end if;
    if v_fb <> '' then v_seen_fb := v_seen_fb || v_fb; end if;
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

-- Legacy overload from before the batch-aware RPC; admin never calls it.
drop function if exists public.import_requests(jsonb);

notify pgrst, 'reload schema';
