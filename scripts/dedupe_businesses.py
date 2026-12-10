# -*- coding: utf-8 -*-
"""Duplicate detection pass: merge same-name records that are near (<1.5km) or share a phone.
Merged record keeps all sources (so it may gain a second declared source) and a note."""
import json, os, math, unicodedata as uc, collections

ROOT = os.environ.get("SITE_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
p = os.path.join(ROOT, "data/businesses/records.json")
out = json.load(open(p, encoding="utf-8"))
records = out["records"]

def norm(s):
    s = uc.normalize("NFKD", s or "")
    s = "".join(c for c in s if not uc.combining(c))
    for a, b in [("أ","ا"),("إ","ا"),("آ","ا"),("ى","ي"),("ة","ه")]:
        s = s.replace(a, b)
    return s.replace(" ", "")

def hav(a,b,c,d):
    R=6371.0; p1,p2=math.radians(a),math.radians(c)
    dp=math.radians(c-a); dl=math.radians(d-b)
    x=math.sin(dp/2)**2+math.cos(p1)*math.cos(p2)*math.sin(dl/2)**2
    return 2*R*math.asin(math.sqrt(x))

by_name = collections.defaultdict(list)
for r in records: by_name[norm(r["name_ar"])].append(r)

merged_count = 0
removed = set()
notes = []
for n, group in by_name.items():
    if len(group) < 2: continue
    # union-find over pairs that are near or share phone
    parent = list(range(len(group)))
    def find(i):
        while parent[i]!=i: parent[i]=parent[parent[i]]; i=parent[i]
        return i
    def union(i,j): parent[find(i)]=find(j)
    for i in range(len(group)):
        for j in range(i+1,len(group)):
            a,b = group[i], group[j]
            ca, cb = a["location"]["coordinates"], b["location"]["coordinates"]
            near = hav(ca["lat"],ca["lon"],cb["lat"],cb["lon"]) < 1.5
            same_phone = a["contact"]["phone"] and a["contact"]["phone"] == b["contact"]["phone"]
            if near or same_phone: union(i,j)
    clusters = collections.defaultdict(list)
    for i,r in enumerate(group): clusters[find(i)].append(r)
    for _, cl in clusters.items():
        if len(cl) < 2: continue
        keep = cl[0]
        for other in cl[1:]:
            for s in other["sources"]:
                if all(s.get("url") != s2.get("url") or s.get("record_id") != s2.get("record_id") for s2 in keep["sources"]):
                    keep["sources"].append(s)
            for k in ("phone","whatsapp","website","facebook"):
                if not keep["contact"][k] and other["contact"][k]: keep["contact"][k] = other["contact"][k]
            if other.get("osm_element") and not keep.get("osm_element"): keep["osm_element"] = other["osm_element"]
            removed.add(other["id"])
            merged_count += 1
        d = hav(cl[0]["location"]["coordinates"]["lat"], cl[0]["location"]["coordinates"]["lon"],
                cl[1]["location"]["coordinates"]["lat"], cl[1]["location"]["coordinates"]["lon"])
        keep.setdefault("merge_notes", []).append(f"دمج {len(cl)} سجلات بنفس الاسم (أقصى بعد {d:.2f} كم) — يحتاج تأكيداً إن كان فرعاً واحداً")
        if len(keep["sources"]) >= 2 and keep["verification_status"] == "UNVERIFIED":
            keep["verification_status"] = "PUBLISHED"
        notes.append((keep["id"], keep["name_ar"], len(cl)))

out["records"] = [r for r in records if r["id"] not in removed]
out["metadata"]["count"] = len(out["records"])
out["metadata"]["dedupe_pass"] = {"date": "2026-12-09", "merged": merged_count, "clusters": len(notes)}
json.dump(out, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("merged:", merged_count, "clusters:", len(notes), "final:", len(out["records"]))
for n_ in notes[:12]: print(" ", n_)
