import os, pathlib, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import build_blog

root = pathlib.Path(__file__).resolve().parent.parent
mig = (root / "supabase/migrations/023_blog_article_images.sql").read_text(encoding="utf-8")
admin = (root / "admin/admin.js").read_text(encoding="utf-8")
admin_html = (root / "admin/index.html").read_text(encoding="utf-8")
suggest = (root / "scripts/blog_suggest.html").read_text(encoding="utf-8")

# Schema + storage bucket with server-side limits and scoped policies.
for needle in ["blog_posts", "blog_suggestions", "image_url", "blog-images",
               "5242880", "image/jpeg", "image/webp",
               "blog_images_suggestion_insert", "suggestions/%",
               "blog_images_admin_insert", "articles/%",
               "has_role(array['owner','editor'])"]:
    assert needle in mig, needle

# Admin: upload field, preview, remove, preserve on status change, carry
# a suggestion's image into the published post.
for needle in ['id="blog-image"', 'id="blog-image-preview"', 'id="blog-image-remove"']:
    assert needle in admin_html, needle
for needle in ["blogUploadImage", "blogImagePreview", "blogImageError",
               "sb.storage.from('blog-images')", "row.image_url=url",
               "row.image_url=null"]:
    assert needle in admin, needle

# Public suggestions: article image is admin-only (2027-01-01) — no upload
# field, no storage call, no image_url in the submitted row.
for needle in ['id="suggest-image"', "suggest-image-preview", "imageError",
               "/storage/v1/object/blog-images/", "row.image_url"]:
    assert needle not in suggest, needle
assert "if(x.image_url)row.image_url" not in admin
mig26 = (root / "supabase/migrations/026_blog_image_admin_only.sql").read_text(encoding="utf-8")
assert "drop policy if exists blog_images_suggestion_insert" in mig26

# Public rendering: only https images, hero/card/og/twitter/JSON-LD.
assert build_blog.valid_image({"image_url": "https://x.example/a.jpg"}) == "https://x.example/a.jpg"
assert build_blog.valid_image({"image_url": "javascript:alert(1)"}) == ""
assert build_blog.valid_image({"image_url": "http://x.example/a.jpg"}) == ""
assert build_blog.valid_image({}) == ""
page = build_blog.page("t", "d", 2, "blog/x/", "<p>b</p>", None, "https://x.example/a.jpg")
assert 'property="og:image" content="https://x.example/a.jpg"' in page
assert 'name="twitter:image" content="https://x.example/a.jpg"' in page
page = build_blog.page("t", "d", 2, "blog/x/", "<p>b</p>")
assert "og-ar.png" in page  # default share image preserved
src = (root / "scripts/build_blog.py").read_text(encoding="utf-8")
for needle in ["article-hero", "blog-card-img", 'ld["image"]', "image_url"]:
    assert needle in src, needle
# Validator allowlist: blog hero/card <img src> lives in Supabase Storage.
validate = (root / "tests/validate.py").read_text(encoding="utf-8")
assert r"icpqzsemkqnelijqzllh\.supabase\.co/storage/v1/object/public/blog-images/" in validate
print("blog image upload ok")
