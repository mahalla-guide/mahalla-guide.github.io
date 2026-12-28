# -*- coding: utf-8 -*-
import pathlib
root=pathlib.Path(__file__).resolve().parent.parent
r=(root/"robots.txt").read_text(encoding="utf-8")
for bot in ("GPTBot","ClaudeBot","Google-Extended","CCBot","Bytespider","PerplexityBot","Meta-ExternalAgent"):
    assert f"User-agent: {bot}\nDisallow: /" in r, bot
assert "User-agent: Googlebot" not in r and "User-agent: Bingbot" not in r
assert "User-agent: *\nAllow: /" in r
assert "noai, noimageai" in (root/"scripts/brand_identity.py").read_text(encoding="utf-8")
assert "ROBOTS_TXT" in (root/"scripts/build_site.py").read_text(encoding="utf-8")
print("ai crawler block ok")
