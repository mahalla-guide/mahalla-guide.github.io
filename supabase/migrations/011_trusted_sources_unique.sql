-- Trusted sources (Overture/Wikidata): database anti-duplication guarantee,
-- same pattern as migration 006 for daily_osm. At most one proposal per
-- source element id, ever (any status). Scripts treat 23505/409 as
-- already_proposed. Safe to re-run.

create unique index if not exists requests_trusted_source_element_unique
  on public.requests (source, (payload ->> 'معرف عنصر المصدر'))
  where source in ('daily_overture', 'wikidata')
    and (payload ->> 'معرف عنصر المصدر') is not null;
