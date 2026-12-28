-- 016: repair import payload loss (2026-12-29).
-- Live import_requests had drifted from migration 013 and stored payloads
-- stripped of phone/address/description, so 130 imported activities
-- published with no phone. Re-applying migration 013 restores the exact
-- function; this file records that the live function must match 013.
-- Activation: run migration 013 in Supabase SQL Editor, then verify a
-- test import payload keeps رقم هاتف النشاط / العنوان بالتفصيل /
-- وصف مختصر للنشاط / موافقة نشر رقم الهاتف / الموقع أو صفحة فيسبوك.
notify pgrst, 'reload schema';
