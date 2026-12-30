import importlib.util, os, pathlib, re
root = pathlib.Path(__file__).resolve().parent.parent
mig = (root / "supabase/migrations/024_business_images.sql").read_text(encoding="utf-8")
admin = (root / "admin/admin.js").read_text(encoding="utf-8")
admin_html = (root / "admin/index.html").read_text(encoding="utf-8")
bridge_src = (root / "scripts/publish_bridge.py").read_text(encoding="utf-8")
build_src = (root / "scripts/build_directory.py").read_text(encoding="utf-8")
validate = (root / "tests/validate.py").read_text(encoding="utf-8")

# Bucket: public read, admin-only write, server-side limits. No visitor upload.
for needle in ["business-images", "5242880", "image/jpeg", "image/webp",
               "business_images_public_read", "business_images_admin_insert",
               "business_images_admin_update", "business_images_admin_delete",
               "has_role(array['owner','editor'])"]:
    assert needle in mig, needle
assert "to anon" not in mig, "visitors must not upload activity images"

# Admin edit form: upload field, preview, remove, preserve across hide/show.
for needle in ['id="be-image"', 'id="be-image-preview"', 'id="be-image-remove"',
               "admin.css?v=20261230-5", "admin.js?v=20261230-5"]:
    assert needle in admin_html, needle
for needle in ["bizUploadImage", "bizImagePreview", "bizImageUrl",
               "sb.storage.from('business-images')", "fields.image_url=url",
               "fields.image_url=$('be-image-remove').checked?null",
               "bizDeleteStoredImage(oldImage)", "هجرة 024"]:
    assert needle in admin, needle

# Bridge: whitelist + exact bucket URL only, applied onto the record.
spec = importlib.util.spec_from_file_location("pb", root / "scripts/publish_bridge.py")
pb = importlib.util.module_from_spec(spec); spec.loader.exec_module(pb)
good = ("https://icpqzsemkqnelijqzllh.supabase.co/storage/v1/object/public/"
        "business-images/b00286-abc123.jpg")
assert pb.BUSINESS_IMAGE_RE.match(good)
for bad in ["https://example.com/x.jpg",
            "https://icpqzsemkqnelijqzllh.supabase.co/storage/v1/object/public/blog-images/x.jpg",
            "javascript:alert(1)", ""]:
    assert not pb.BUSINESS_IMAGE_RE.match(bad), bad
assert "image_url" in pb.OVERRIDE_FIELDS
rec = {"id": "b1", "name_ar": "نشاط", "category_slug": "health",
       "contact": {}, "location": {}, "sources": []}
class Ctx: sectors = {"health"}; sub_sector = {}; villages = {}; unit_id_by_name = {}
assert pb.validate_override_fields({"image_url": good}, Ctx, rec) is None
assert pb.validate_override_fields({"image_url": None}, Ctx, rec) is None
assert pb.validate_override_fields({"image_url": "https://example.com/x.jpg"}, Ctx, rec)
edited = pb.apply_edit(dict(rec, contact={}, location={}, sources=[]),
                       {"image_url": good}, Ctx, {"updated_at": "2026-12-30"})
assert edited["image_url"] == good
edited = pb.apply_edit(dict(rec, contact={}, location={}, sources=[], image_url=good),
                       {"image_url": None}, Ctx, {"updated_at": "2026-12-30"})
assert edited["image_url"] is None

# Public rendering: hero figure, og/twitter image, JSON-LD image, default kept.
for needle in ["activity_image", "biz-figure", "biz-img", 'ld["image"]',
               'name="twitter:image"', "image=_img"]:
    assert needle in build_src, needle
assert r"business-images/" in validate
css = (root / "assets/css/style.css").read_text(encoding="utf-8")
assert ".biz-img" in css
print("activity image upload ok")
