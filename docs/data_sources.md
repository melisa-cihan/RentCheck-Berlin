# Data sources

Status of every external source. Probes: `python scripts/probe_sources.py --label <where>`;
raw results in `data/raw/probes/<label>.jsonl`.

Probe date: 2026-10-17, from home IP (`--label local`) and BHT cluster (`--label cluster`,
egress 141.64.3.221). Results identical.

## Current listings

| Source | Access | Status | Volume (2026-10-17) | Collected fields |
|---|---|---|---|---|
| ImmoScout24 web | HTML | 401 blocked | – | – |
| ImmoScout24 mobile API | JSON, undocumented (route from Fredy) | **collecting** | 4,370 active, 88 pages × 50 | search: total rent, m², rooms, address, lat/lon, private flag; exposé: Kaltmiete, Nebenkosten, heating, construction year, condition, equipment, floor, PLZ, district, descriptions |
| Immowelt | HTML search page | **collecting, page 1 only** | ~6,300 active | Kaltmiete, rooms, m², floor, energy class, street address, teaser. Paging backend and exposés are behind DataDome (403 + captcha) → not reachable, no workaround. |
| Kleinanzeigen | HTML | **collecting** | 50 pages × ~27 (portal limit) | search: price, m², rooms, PLZ; detail: all attributes, tags, description, street, private/commercial |
| inberlinwohnen.de | HTML (Livewire JSON) | **collecting** | 457 flats, 46 pages | Nettokaltmiete, Nebenkosten, construction year, area, rooms, floor, energy value, exact address + lat/lon, company, WBS hint |
| WG-Gesucht (flats) | HTML | blocked (captcha page, no listing markup) | – | – |

## Reference / geo / finance

| Source | URL | Probe | Notes |
|---|---|---|---|
| Mietspiegel Berlin | https://mietspiegel.berlin.de/ | 200 ok | PDF/table download next. |
| Wohnlage WFS 2015 | https://gdi.berlin.de/services/wfs/wohnlagenadr2015 | 200 ok (GetCapabilities) | 2026 layer still to find. |
| GDI GeoNetwork search API | https://gdi.berlin.de/geonetwork/ | 404 on `/srv/api/search/records/_search` | Find correct catalogue endpoint. |
| ODIS PLZ | https://daten.odis-berlin.de/de/dataset/plz/ | 200 ok | |
| Nominatim | https://nominatim.openstreetmap.org/ | 200 ok | Max 1 req/s, cache. |
| Bundesbank SDMX | https://api.statistiken.bundesbank.de/rest/data/BBIM1/... | 200 ok (CSV) | Mortgage rates. |

## Historic data (backup / longitudinal)

| Source | Access | Status | Notes |
|---|---|---|---|
| RWI-GEO-RED Campus File (FDZ Ruhr) | Download after accepting terms | site 200 ok; not yet downloaded | ImmoScout24 listings. Panel: 15 largest cities incl. Berlin, long period. Cross-section v7: all Germany 2025. PLZ-level location. Teaching/master-thesis use allowed; no raw redistribution. |
| Wayback Machine CDX – ImmoScout exposés | `web.archive.org/cdx/search/cdx` | CDX works (slow, 10–30 s/query) | Captures since 2023 all share one digest (~3.5 KB) → archived bot-challenge page, **no listing content**. Older years untested. |
| Wayback Machine – Immowelt / Kleinanzeigen | CDX | to test | |
