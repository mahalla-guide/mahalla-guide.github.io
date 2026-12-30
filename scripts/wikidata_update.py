# -*- coding: utf-8 -*-
"""Wikidata (CC0) check -> review proposals (source=wikidata).

SPARQL around El Mahalla for items with coordinates whose type is a
directory-relevant institution (mosque, church, school, university,
hospital, museum, library, stadium, station...). Same shared proposal
pipeline: status جديد, cap 20/run, dedupe by QID/name/phone/proximity,
6 km anchor scope (excludes e.g. Tanta items), never auto-published.
Wikidata rarely carries phones; consent نعم only if a phone is published
in the item (P1329). Runs daily (Yusuf 2026-12-27); 20/run cap drains backlog.
"""
import argparse, json, os, re, sys, urllib.parse, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import daily_source_update as dsu
import source_proposals as sp

SOURCE = "wikidata"
SPARQL_URL = "https://query.wikidata.org/sparql"
USER_AGENT = "mahalla-guide wikidata-update (https://www.daleelelmahalla.com; contact via site)"

# Wikidata type QID -> (sector, subcategory or None, Arabic type label)
TYPE_MAP = {
 "Q32815": ("public-services", "worship", "مسجد"),          # mosque
 "Q16970": ("public-services", "worship", "كنيسة"),          # church
 "Q3914": ("education", "public-schools", "مدرسة"),          # school
 "Q875538": ("education", "public-schools", "مدرسة حكومية"), # public school
 "Q3918": ("education", "institutes", "جامعة"),              # university
 "Q16917": ("health-medical", "hospitals", "مستشفى"),        # hospital
 "Q33506": ("events-entertainment", None, "متحف"),           # museum
 "Q7075": ("education", "libraries", "مكتبة"),               # library
 "Q483110": ("events-entertainment", None, "استاد"),         # stadium
 "Q55488": ("automotive-transport", None, "محطة قطار"),      # railway station
 "Q16560": ("events-entertainment", None, "قصر"),            # palace
 "Q179700": ("public-services", None, "مبنى حكومي"),         # government building
}
QUERY = """
SELECT ?item ?itemLabel ?coord ?type ?phone ?website WHERE {
  SERVICE wikibase:around {
    ?item wdt:P625 ?coord.
    bd:serviceParam wikibase:center "Point(31.1636 30.9685)"^^geo:wktLiteral.
    bd:serviceParam wikibase:radius "20".
  }
  ?item wdt:P31 ?type.
  VALUES ?type { %s }
  OPTIONAL { ?item wdt:P1329 ?phone. }
  OPTIONAL { ?item wdt:P856 ?website. }
  SERVICE wikibase:label { bd:serviceParam wikibase:language "ar,en". }
}
""" % " ".join("wd:" + q for q in TYPE_MAP)


def parse_bindings(bindings):
    out, seen = [], set()
    for b in bindings:
        qid = b["item"]["value"].rsplit("/", 1)[-1]
        if qid in seen:
            continue
        type_qid = b["type"]["value"].rsplit("/", 1)[-1]
        if type_qid not in TYPE_MAP:
            continue
        name = (b.get("itemLabel") or {}).get("value", "").strip()
        if not name or name == qid:
            continue
        m = re.match(r"Point\(([-\d.]+) ([-\d.]+)\)", b["coord"]["value"])
        if not m:
            continue
        seen.add(qid)
        sector, sub, label = TYPE_MAP[type_qid]
        out.append({
            "element": qid, "name": name, "sector": sector, "sub": sub,
            "lat": float(m.group(2)), "lon": float(m.group(1)),
            "phone": (b.get("phone") or {}).get("value"),
            "website": (b.get("website") or {}).get("value"),
            # Source is admin-only (2026-12-30): keep it in source_label /
            # extra payload fields, never in the public description.
            "description": f"{label} في مدينة المحلة الكبرى وقراها.",
            "source_label": "Wikidata (CC0)",
            "specialty_text": label,
            "extra": {"معرف Wikidata": qid,
                      "رابط Wikidata": f"https://www.wikidata.org/wiki/{qid}"},
        })
    out.sort(key=lambda c: c["element"])
    return out


def fetch_bindings():
    url = SPARQL_URL + "?" + urllib.parse.urlencode({"query": QUERY})
    req = urllib.request.Request(url, headers={
        "Accept": "application/sparql-results+json", "User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=120) as resp:
        return json.loads(resp.read().decode("utf-8"))["results"]["bindings"]


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--input", help="SPARQL JSON results file instead of fetching")
    ap.add_argument("--existing-requests")
    ap.add_argument("--max-proposals", type=int, default=sp.DEFAULT_CAP)
    ap.add_argument("--report"); ap.add_argument("--summary")
    args = ap.parse_args()
    if args.input:
        with open(args.input, encoding="utf-8") as f:
            bindings = json.load(f)["results"]["bindings"]
    else:
        try:
            bindings = fetch_bindings()
        except Exception as ex:
            print(f"فشل جلب Wikidata: {ex} — لم يُدخل شيء", file=sys.stderr)
            return 1
    candidates = parse_bindings(bindings)
    existing = None
    if args.existing_requests:
        with open(args.existing_requests, encoding="utf-8") as f:
            existing = json.load(f)
    report, _, code = sp.run(SOURCE, candidates, cap=args.max_proposals,
                             dry_run=args.dry_run, existing_requests=existing)
    summary = sp.markdown_summary(report, "فحص Wikidata (مصدر موثوق CC0)")
    print(summary)
    if args.report:
        with open(args.report, "w", encoding="utf-8") as f:
            json.dump(report, f, ensure_ascii=False, indent=2)
    if args.summary:
        with open(args.summary, "w", encoding="utf-8") as f:
            f.write(summary)
    return code


if __name__ == "__main__":
    sys.exit(main())
