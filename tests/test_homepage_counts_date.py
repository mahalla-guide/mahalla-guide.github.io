# -*- coding: utf-8 -*-
"""Homepage counts date must be build date in Africa/Cairo, not hardcoded."""
import pathlib, re
src = pathlib.Path(__file__).resolve().parent.parent.joinpath("scripts/build_site.py").read_text(encoding="utf-8")
assert 'ZoneInfo("Africa/Cairo")' in src
assert not re.search(r'TODAY\s*=\s*"\d{4}-\d{2}-\d{2}"', src), "TODAY must not be hardcoded"
print("homepage counts date auto: ok")
