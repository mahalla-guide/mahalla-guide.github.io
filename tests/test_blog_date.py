import os,sys
sys.path.insert(0,os.path.join(os.path.dirname(__file__),"..","scripts"))
import build_blog
# published_at is the approval instant (UTC); the displayed date is its
# calendar date in Egypt, so approval after local midnight is not dated
# the previous UTC day.
cases=[("2026-12-29T22:55:02.613+00:00","2026-12-30"),
       ("2026-12-29T22:00:00Z","2026-12-30"),
       ("2026-12-29T21:59:00+00:00","2026-12-29"),
       ("2026-12-29T05:08:13+00:00","2026-12-29"),
       ("2026-07-01T21:30:00+00:00","2026-07-02"),  # Egypt DST (UTC+3)
       ("2026-12-29","2026-12-29"),("","")]
for raw,want in cases:
    got=build_blog.display_date({"published_at":raw})
    assert got==want,(raw,got,want)
src=open(os.path.join(os.path.dirname(__file__),"..","scripts","build_blog.py"),encoding="utf-8").read()
assert 'str(p.get("published_at") or "")[:10]' not in src
print("ok")
