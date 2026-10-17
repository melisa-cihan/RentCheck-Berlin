# Data sources

Status of every external source. Probes: `python scripts/probe_sources.py --label <where>`;
raw results in `data/raw/probes/<label>.jsonl`.

Probe date: 2026-10-17, from home IP (`--label local`). Cluster probe pending (VPN needed).

## Current listings

| Source | Access | Probe (home IP) | Notes |
|---|---|---|---|
| ImmoScout24 web search | HTML | **401 blocked** | Bot protection on plain requests. |
| ImmoScout24 mobile API | JSON (undocumented, reverse-engineered by Fredy) | not probed | Needs app User-Agent impersonation. Decision pending, see `decisions.md`. |
| Immowelt | HTML | 200 ok | Candidate for own adapter. |
| Kleinanzeigen | HTML | 200 ok | Candidate for own adapter. |
| WG-Gesucht (flats) | HTML | 200, captcha marker in page | Listing markup not found in response → treat as blocked until verified. |
| inberlinwohnen.de | HTML | 200 ok | Municipal landlords, control group. |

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
