import os,sys
sys.path.insert(0,os.path.join(os.path.dirname(__file__),"..","scripts"))
import build_blog
ROOT=os.path.join(os.path.dirname(__file__),"..")
# Blog pages (the only generator not using brand_html) carry the favicon.
for depth,base in ((1,"../"),(2,"../../")):
    h=build_blog.page("t","d",depth,"blog/","<p>x</p>")
    for needle in [f'href="{base}favicon.svg"',f'href="{base}assets/images/favicon-16.png"',
                   f'href="{base}assets/images/favicon-32.png"',f'href="{base}assets/images/favicon.ico"',
                   f'href="{base}assets/images/apple-touch-icon.png"']:
        assert needle in h,needle
# Root favicon.svg exists and matches the official mark in assets/images.
root_svg=open(os.path.join(ROOT,"favicon.svg"),encoding="utf-8").read()
asset_svg=open(os.path.join(ROOT,"assets/images/favicon.svg"),encoding="utf-8").read()
assert root_svg==asset_svg and "<svg" in root_svg
# Generated blog pages on disk link it too.
for rel in ("blog/index.html","blog/suggest/index.html"):
    assert "favicon-32.png" in open(os.path.join(ROOT,rel),encoding="utf-8").read(),rel
print("ok")
