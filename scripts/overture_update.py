# -*- coding: utf-8 -*-
"""Daily Overture Maps Places check -> review proposals (source=daily_overture).

Overture releases monthly; checked daily (Yusuf 2026-12-27) — dedupe
prevents repeats from the same release and the 20/run cap drains the
backlog day by day. This fetches the latest release's
Places in the Mahalla bounding box from the official Azure mirror via the
STAC catalog + DuckDB GeoParquet range reads (only the intersecting
partition file, bbox-filtered), keeps the same scope rule as the original
Overture merge (scripts/build_overture.py: Mahalla locality, or generic
locality within 6 km of an anchor; other markaz localities excluded), and
feeds genuinely new places into the shared proposal pipeline
(scripts/source_proposals.py): status جديد, cap 20/run, dedupe by
overture_id/name/phone/proximity, email via the existing insert trigger.
Nothing auto-publishes. Requires duckdb (pip install duckdb) in Actions.

--input accepts a GeoJSON FeatureCollection (overturemaps CLI output) or a
JSON list of row dicts for offline testing/dry runs.
"""
import argparse, json, os, sys, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import daily_source_update as dsu
import source_proposals as sp

SOURCE = "daily_overture"
STAC_ROOT = "https://stac.overturemaps.org/catalog.json"
USER_AGENT = "mahalla-guide overture-update (https://www.daleelelmahalla.com; contact via site)"
MAHALLA_LOCALITIES = {"المحلة الكبرى قسم 1", "المحلة الكبرى قسم 2", "مركز المحلة الكبرى",
                      "el-mahalla el-kubra", "el mahalla el kobra", "المحلة الكبرى"}
GENERIC = {"الغربية", None, "", "egypt", "مصر"}

# Category map: scripts/build_overture.py OMAP plus Dec-2026 taxonomy names.
OMAP = {
 "fashion_and_apparel_store": ("trade-shopping", "clothing"),
 "restaurant": ("food-restaurants", "restaurants"),
 "casual_eatery": ("food-restaurants", "restaurants"),
 "fast_food_restaurant": ("food-restaurants", "fast-food"),
 "cafe": ("food-restaurants", "cafes"), "coffee_shop": ("food-restaurants", "cafes"),
 "hardware_home_and_garden_store": ("trade-shopping", "home-supplies"),
 "shopping": ("trade-shopping", None), "shopping_mall": ("trade-shopping", None),
 "specialty_store": ("trade-shopping", None), "department_store": ("trade-shopping", None),
 "convenience_store": ("trade-shopping", "grocery"),
 "warehouse_club_store": ("trade-shopping", "supermarket"),
 "sporting_goods_store": ("trade-shopping", None),
 "second_hand_store": ("trade-shopping", None),
 "animal_and_pet_store": ("trade-shopping", None),
 "food_and_beverage_store": ("trade-shopping", "grocery"),
 "electronics_store": ("trade-shopping", "electronics"),
 "personal_care_and_beauty_store": ("trade-shopping", None),
 "flowers_and_gifts_store": ("trade-shopping", None),
 "books_music_and_video_store": ("trade-shopping", None),
 "arts_crafts_and_hobby_store": ("trade-shopping", None),
 "vehicle_parts_store": ("automotive-transport", "spare-parts"),
 "vehicle_dealer": ("automotive-transport", "car-dealers"),
 "dental_clinic": ("health-medical", "dental"),
 "hospital": ("health-medical", "hospitals"),
 "outpatient_care_facility": ("health-medical", "clinics"),
 "pediatric_clinic": ("health-medical", "clinics"),
 "vision_or_eye_care_clinic": ("health-medical", "clinics"),
 "medical_service": ("health-medical", "clinics"),
 "pharmacy_and_drug_store": ("health-medical", "pharmacies"),
 "diagnostics_imaging_or_lab_service": ("health-medical", "labs"),
 "health_care": ("health-medical", "clinics"),
 "specialized_health_care": ("health-medical", "clinics"),
 "physical_medicine_and_rehabilitation": ("health-medical", "physical-therapy"),
 "surgery": ("health-medical", "clinics"),
 "reproductive_perinatal_and_womens_care": ("health-medical", "clinics"),
 "professional_service": ("professional-services", None),
 "corporate_or_business_office": ("professional-services", None),
 "b2b_service": ("professional-services", None),
 "b2b_office_and_professional_service": ("professional-services", None),
 "b2b_transportation_and_storage_service": ("professional-services", None),
 "technical_service": ("professional-services", "it-services"),
 "printing_service": ("professional-services", "printing"),
 "design_service": ("professional-services", None),
 "media_service": ("professional-services", None),
 "attorney_or_law_firm": ("professional-services", "lawyers"),
 "legal_service": ("professional-services", "lawyers"),
 "real_estate_service": ("professional-services", None),
 "travel_service": ("professional-services", None),
 "travel_and_transportation": ("automotive-transport", None),
 "muslim_place_of_worship": ("public-services", "worship"),
 "christian_place_of_worship": ("public-services", "worship"),
 "religious_organization": ("public-services", "ngos"),
 "government_office": ("public-services", "government-offices"),
 "community_and_government": ("public-services", None),
 "community_center": ("public-services", "community-centers"),
 "civic_organization": ("public-services", "ngos"),
 "social_or_community_service": ("public-services", "ngos"),
 "youth_organization": ("public-services", "community-centers"),
 "police_station": ("public-services", "government-offices"),
 "train_station": ("automotive-transport", None),
 "library": ("education", "libraries"),
 "place_of_learning": ("education", None), "education": ("education", None),
 "educational_service": ("education", None), "tutoring_service": ("education", None),
 "specialty_school": ("education", None), "high_school": ("education", "public-schools"),
 "middle_school": ("education", "public-schools"),
 "elementary_school": ("education", "public-schools"),
 "preschool": ("education", "nurseries"),
 "college_university": ("education", "institutes"),
 "research_institute": ("education", "institutes"),
 "gym": ("events-entertainment", "clubs"),
 "sport_or_fitness_facility": ("events-entertainment", "clubs"),
 "sport_or_recreation_club": ("events-entertainment", "clubs"),
 "sport_league": ("events-entertainment", "clubs"),
 "stadium_arena": ("events-entertainment", None),
 "wellness_service": ("events-entertainment", None),
 "event_or_party_service": ("events-entertainment", "event-planning"),
 "event_venue": ("events-entertainment", "wedding-halls"),
 "music_venue": ("events-entertainment", "entertainment-venues"),
 "art_gallery": ("events-entertainment", None),
 "historic_site": ("events-entertainment", None),
 "lodging": ("events-entertainment", "rest-houses"), "hotel": ("events-entertainment", "rest-houses"),
 "automotive_service": ("maintenance-crafts", "car-repair"),
 "vehicle_service": ("maintenance-crafts", "car-repair"),
 "auto_dealer": ("automotive-transport", "car-dealers"),
 "gas_station": ("automotive-transport", None),
 "home_service": ("maintenance-crafts", None),
 "building_or_construction_service": ("maintenance-crafts", "contracting"),
 "personal_or_beauty_service": ("maintenance-crafts", None),
 "animal_or_pet_service": ("maintenance-crafts", None),
 "laundry_service": ("maintenance-crafts", None),
 "manufacturer": ("industry-factories", None),
 "farm": ("agriculture-livestock", None),
 "agricultural_service": ("agriculture-livestock", None),
 "bank_or_credit_union": ("financial-services", "banks"),
 "financial_service": ("financial-services", None),
 "atm": ("financial-services", None),
 "food_service": ("food-restaurants", None),
}


def _first(v):
    return v[0] if isinstance(v, list) and v else None


def rows_to_candidates(rows, anchor_list, release=""):
    """Overture rows (dicts) -> proposal candidates + skip counts.
    Scope mirrors build_overture.py locality rules."""
    out, skipped = [], {"unnamed": 0, "unmapped": 0, "other_markaz": 0,
                        "far": 0, "closed": 0}
    for r in rows:
        name = (r.get("name") or "").strip()
        if not name:
            skipped["unnamed"] += 1; continue
        cat = r.get("basic_category") or r.get("category")
        if cat not in OMAP:
            skipped["unmapped"] += 1; continue
        if (r.get("operating_status") or "") in ("closed", "permanently_closed"):
            skipped["closed"] += 1; continue
        lat, lon = float(r["lat"]), float(r["lon"])
        addr = _first(r.get("addresses")) or {}
        locality = (addr.get("locality") or "").strip() or None
        loc_l = locality.lower() if locality else None
        anchor, dist = dsu.nearest_anchor({"lat": lat, "lon": lon}, anchor_list)
        if loc_l in MAHALLA_LOCALITIES:
            if dist > 12:
                skipped["far"] += 1; continue
        elif loc_l in GENERIC:
            if dist > dsu.MAX_DISTANCE_KM:
                skipped["far"] += 1; continue
        else:
            skipped["other_markaz"] += 1; continue
        sector, sub = OMAP[cat]
        website = _first(r.get("websites")) or _first(r.get("socials"))
        freeform = (addr.get("freeform") or "").strip()
        out.append({
            "element": r["id"], "name": name, "sector": sector, "sub": sub,
            "lat": lat, "lon": lon,
            "phone": _first(r.get("phones")),
            "website": website,
            "address": (f"{freeform}، {locality}" if freeform and locality else freeform) or None,
            # Source is admin-only (2026-12-30): release stays in
            # source_label / extra payload fields; description falls back
            # to the area wording in source_proposals.
            "description": None,
            "source_label": f"Overture Maps Places {release} (CDLA-Permissive-2.0)".strip(),
            "specialty_text": f"تصنيف Overture: {cat}",
            "extra": {"معرف Overture": r["id"], "تصنيف Overture": cat,
                      "إصدار Overture": release or None,
                      "ثقة Overture": r.get("confidence")},
        })
    out.sort(key=lambda c: str(c["element"]))
    return out, skipped


def geojson_to_rows(data):
    rows = []
    for f in data.get("features", []):
        p = f.get("properties") or {}
        lon, lat = f["geometry"]["coordinates"][:2]
        rows.append({"id": f.get("id") or p.get("id"),
                     "name": (p.get("names") or {}).get("primary"),
                     "basic_category": p.get("basic_category") or
                         (p.get("taxonomy") or {}).get("primary") or
                         (p.get("categories") or {}).get("primary"),
                     "operating_status": p.get("operating_status"),
                     "confidence": p.get("confidence"), "lat": lat, "lon": lon,
                     "phones": p.get("phones"), "websites": p.get("websites"),
                     "socials": p.get("socials"), "addresses": p.get("addresses")})
    return rows


def _get_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.loads(resp.read().decode("utf-8"))


def latest_release():
    return _get_json(STAC_ROOT)["latest"]


def partition_urls(release, bb):
    """Azure parquet URLs whose STAC bbox intersects bb=(s,w,n,e)."""
    s, w, n, e = bb
    coll = _get_json(f"https://stac.overturemaps.org/{release}/places/place/collection.json")
    urls = []
    for link in coll.get("links", []):
        if link.get("rel") != "item":
            continue
        item = _get_json(link["href"])
        b = item.get("bbox") or []
        if len(b) == 4 and not (b[2] < w or b[0] > e or b[3] < s or b[1] > n):
            asset = (item.get("assets") or {}).get("azure") or {}
            if asset.get("href"):
                urls.append(asset["href"])
    return urls


def fetch_rows(release, bb):
    """DuckDB range-read of the intersecting GeoParquet partition(s)."""
    import duckdb
    from urllib.parse import urlparse
    proxy = os.environ.get("https_proxy") or os.environ.get("HTTPS_PROXY")
    parsed = urlparse(proxy) if proxy else None
    for k in list(os.environ):
        if "proxy" in k.lower():
            del os.environ[k]
    con = duckdb.connect()
    if parsed and parsed.hostname:
        con.execute("SET http_proxy=?", [f"{parsed.hostname}:{parsed.port}"])
        if parsed.username:
            con.execute("SET http_proxy_username=?", [parsed.username])
        if parsed.password:
            con.execute("SET http_proxy_password=?", [parsed.password])
    con.execute("INSTALL httpfs; LOAD httpfs; INSTALL spatial; LOAD spatial;")
    s, w, n, e = bb
    rows = []
    for url in partition_urls(release, bb):
        q = f"""SELECT id, (names)."primary", basic_category,
                       (taxonomy)."primary", operating_status, confidence,
                       ST_X(geometry), ST_Y(geometry), phones, websites,
                       socials, addresses
                FROM read_parquet('{url}', hive_partitioning=true)
                WHERE bbox.xmin BETWEEN {w} AND {e}
                  AND bbox.ymin BETWEEN {s} AND {n}"""
        for r in con.execute(q).fetchall():
            rows.append({"id": r[0], "name": r[1], "basic_category": r[2] or r[3],
                         "operating_status": r[4], "confidence": r[5],
                         "lon": r[6], "lat": r[7], "phones": list(r[8] or []),
                         "websites": list(r[9] or []), "socials": list(r[10] or []),
                         "addresses": [dict(a) for a in (r[11] or [])]})
    return rows


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--input", help="GeoJSON/JSON rows file instead of fetching")
    ap.add_argument("--release", help="Overture release (default: latest via STAC)")
    ap.add_argument("--existing-requests")
    ap.add_argument("--max-proposals", type=int, default=sp.DEFAULT_CAP)
    ap.add_argument("--report"); ap.add_argument("--summary")
    args = ap.parse_args()
    anchor_list = dsu.anchors()
    release = args.release or ""
    if args.input:
        with open(args.input, encoding="utf-8") as f:
            data = json.load(f)
        rows = geojson_to_rows(data) if isinstance(data, dict) else data
    else:
        try:
            release = release or latest_release()
            rows = fetch_rows(release, dsu.bbox(anchor_list))
        except Exception as ex:
            print(f"فشل جلب Overture Maps: {ex} — لم يُدخل شيء", file=sys.stderr)
            return 1
    candidates, skipped = rows_to_candidates(rows, anchor_list, release)
    existing = None
    if args.existing_requests:
        with open(args.existing_requests, encoding="utf-8") as f:
            existing = json.load(f)
    report, _, code = sp.run(SOURCE, candidates, cap=args.max_proposals,
                             dry_run=args.dry_run, existing_requests=existing,
                             anchor_list=anchor_list)
    report["release"] = release or None
    report["fetched_rows"] = len(rows)
    report["skipped"] = skipped
    summary = sp.markdown_summary(report, "فحص Overture Maps اليومي")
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
