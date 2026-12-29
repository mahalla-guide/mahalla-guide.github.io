# Admin must list/edit/hide every published article, incl. repo-seeded ones.
import pathlib
root=pathlib.Path(__file__).resolve().parent.parent
js=(root/'admin/admin.js').read_text(encoding='utf-8')
html=(root/'admin/index.html').read_text(encoding='utf-8')
build=(root/'scripts/build_blog.py').read_text(encoding='utf-8')
mig=(root/'supabase/migrations/019_blog_hidden_and_seed_repo_posts.sql').read_text(encoding='utf-8')
assert "fetch('../data/blog/posts.json'" in js, 'repo posts merged into admin list'
assert 'blogUpsert' in js and "p._repo" in js
assert "$('blog-form').scrollIntoView" in js, 'edit form scrolls into view'
assert "'hidden'" in js and 'value="hidden"' in html
assert 'status=eq.published' not in build, 'sync must see hidden DB copies'
assert 'suppresses the repo copy' in build
assert 'daleel-el-mahalla-city-and-villages' in mig and "status in ('draft','published','hidden')" in mig
assert 'v=20261230-2' in html
assert "$('blog-new').addEventListener('click'" in js, 'new article button wired'
assert "$('blog-form').addEventListener('submit'" in js, 'article form save wired'
assert "$('blog-cancel').addEventListener('click'" in js, 'article form cancel wired'
print('blog admin edit tests passed')
