-- Repair live blog_posts schema drift.
-- The live table predates migration 017 (it already held published posts
-- with author/category columns) and lacks excerpt/updated_at, which the
-- admin blog editor and scripts/build_blog.py require:
--   admin: select order by updated_at, insert/update excerpt+updated_at
--   build: select slug,title,excerpt,body,status,published_at,updated_at
-- Idempotent: safe to run whether or not the columns already exist.

alter table public.blog_posts
  add column if not exists excerpt text not null default '',
  add column if not exists updated_at timestamptz not null default now();

-- Backfill existing posts so cards/meta descriptions are not empty and
-- ordering by updated_at reflects real publication time.
update public.blog_posts
set excerpt = left(regexp_replace(body, '\s+', ' ', 'g'), 160)
where excerpt = '' and body is not null and length(trim(body)) > 0;

update public.blog_posts
set updated_at = coalesce(published_at, created_at, now())
where updated_at is null
   or (published_at is not null and updated_at < published_at);

-- Keep updated_at current on every edit, even if a client forgets it.
create or replace function public.set_blog_posts_updated_at()
returns trigger
language plpgsql
as $$
begin
  new.updated_at := now();
  return new;
end;
$$;

drop trigger if exists blog_posts_set_updated_at on public.blog_posts;
create trigger blog_posts_set_updated_at
  before update on public.blog_posts
  for each row execute function public.set_blog_posts_updated_at();

notify pgrst, 'reload schema';
