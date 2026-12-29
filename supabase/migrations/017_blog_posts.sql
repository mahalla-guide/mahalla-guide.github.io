create table if not exists public.blog_posts(
 id uuid primary key default gen_random_uuid(),
 slug text not null unique check(slug ~ '^[a-z0-9]+(-[a-z0-9]+)*$'),
 title text not null check(length(trim(title))>=3),
 excerpt text not null default '',
 body text not null check(length(trim(body))>=20),
 status text not null default 'draft' check(status in ('draft','published')),
 published_at timestamptz, created_at timestamptz not null default now(),
 updated_at timestamptz not null default now());
alter table public.blog_posts enable row level security;
drop policy if exists blog_public_read on public.blog_posts;
create policy blog_public_read on public.blog_posts for select using(status='published' or public.is_admin());
drop policy if exists blog_admin_write on public.blog_posts;
create policy blog_admin_write on public.blog_posts for all
 using(public.has_role(array['owner','editor'])) with check(public.has_role(array['owner','editor']));
grant select on public.blog_posts to anon,authenticated,service_role;
grant insert,update,delete on public.blog_posts to authenticated,service_role;
insert into public.blog_posts(slug,title,excerpt,body,status,published_at) values
('welcome-to-mahalla-blog','أهلاً بكم في مقالات دليل المحلة الكبرى','قسم جديد لمقالات محلية تساعد أهالي المحلة الكبرى على الوصول إلى الخدمات والأنشطة والقرى.',E'نطلق قسم المقالات في دليل المحلة الكبرى ليكون مساحة محلية مفيدة بجانب الدليل.\n\nسننشر هنا أدلة عملية عن الخدمات والأنشطة والقرى والعزب في مدينة المحلة الكبرى ومركزها، مع روابط مباشرة إلى صفحات الدليل.\n\nهدفنا أن يصل الزائر إلى المعلومة الصحيحة بسرعة، وأن تستفيد الأنشطة المحلية من ظهور أوضح على محركات البحث.','published',now())
on conflict(slug) do nothing;
notify pgrst,'reload schema';

-- Public article suggestions: anyone may submit, only admins review/publish.
create table if not exists public.blog_suggestions(
 id uuid primary key default gen_random_uuid(),
 name text not null check(length(trim(name))>=2),
 phone text not null check(phone ~ '^(\+?20|0)?1[0125][0-9]{8}$'),
 area text not null check(length(trim(area))>=2),
 title text not null check(length(trim(title))>=3),
 body text not null check(length(trim(body))>=20),
 status text not null default 'new' check(status in ('new','approved','rejected')),
 created_at timestamptz not null default now(), reviewed_at timestamptz);
alter table public.blog_suggestions enable row level security;
drop policy if exists blog_suggest_insert on public.blog_suggestions;
create policy blog_suggest_insert on public.blog_suggestions for insert with check(status='new');
drop policy if exists blog_suggest_admin on public.blog_suggestions;
create policy blog_suggest_admin on public.blog_suggestions for all
 using(public.has_role(array['owner','editor','reviewer']))
 with check(public.has_role(array['owner','editor','reviewer']));
grant insert on public.blog_suggestions to anon;
grant select,insert,update,delete on public.blog_suggestions to authenticated,service_role;
notify pgrst,'reload schema';
