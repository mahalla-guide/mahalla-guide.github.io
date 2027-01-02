# -*- coding: utf-8 -*-
"""Homepage search size 2027-01-02: comfortable mobile touch target."""
import os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def test_homepage_search_size():
    css = open(os.path.join(ROOT, "assets/css/style.css"), encoding="utf-8").read()
    assert ".sbox input[type=search]{min-height:56px;padding:14px 16px;font-size:18px" in css
    assert ".sbox .btn{align-self:end;min-height:56px" in css
    assert ".sug button{display:flex;width:100%;min-height:48px" in css

if __name__ == "__main__":
    test_homepage_search_size(); print("ok")
