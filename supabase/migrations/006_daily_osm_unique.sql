-- Daily source update: database-level anti-duplication guarantee.
--
-- Yusuf's rule: the same activity must never be proposed twice. The script
-- (scripts/daily_source_update.py) already dedupes by OSM element, name,
-- phone and proximity+similar-name, but a race or a retry between the
-- check and the insert could still slip a second proposal in. This partial
-- unique index makes that impossible in the database itself: at most one
-- daily_osm request per OpenStreetMap element, ever (any status, so a
-- rejected proposal cannot return either). The script treats the resulting
-- unique-violation (23505 / HTTP 409) as "already proposed" and skips it.
--
-- Safe to re-run. If duplicates already exist when this is first applied,
-- index creation fails loudly instead of deleting anything: resolve the
-- duplicate rows manually first, then re-run.

create unique index if not exists requests_daily_osm_element_unique
  on public.requests ((payload ->> 'معرف عنصر OpenStreetMap'))
  where source = 'daily_osm'
    and (payload ->> 'معرف عنصر OpenStreetMap') is not null;
