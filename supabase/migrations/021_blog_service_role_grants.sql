-- 021: the publish-bridge rebuild reads blog_posts with the service key.
-- The live table predates migration 017 (it lacked excerpt/updated_at until
-- 018), so its grants may not include service_role; without SELECT the blog
-- sync failed silently and draft/hidden articles stayed public (2026-12-29).
grant select, insert, update, delete on public.blog_posts to service_role;
grant select, insert, update, delete on public.blog_suggestions to service_role;
notify pgrst, 'reload schema';
