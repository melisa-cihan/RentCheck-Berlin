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
| **Wohnlage 2026 WFS** | https://gdi.berlin.de/services/wfs/wohnlagenadr2026 | **downloaded** (`mietcheck geo wohnlage`) | Licence dl-de/zero-2-0 (WFS capabilities). 400,505 addresses: street, house number, PLZ, Bezirk, LOR Planungsraum name, Wohnlage, `stadtteil` = Ost/West exactly as defined by the Mietspiegel (old district borders, West-Staaken = Ost). Also used as official geocoder. |
| Ortsteile, Bezirke, LOR 2021 (PLR, BZR) | `gdi.berlin.de/services/wfs/alkis_ortsteile`, `alkis_bezirke`, `lor_2021` | **downloaded** (`mietcheck geo boundaries`) | 97 Ortsteile, 542 Planungsräume; joined onto every address (`mietcheck geo addresses`). Licence: ALKIS layers dl-de/zero-2-0, LOR CC BY 3.0 DE (Amt für Statistik Berlin-Brandenburg). |
| Mietspiegel PDFs 2017–2026 | mietspiegel.berlin.de (brochure, table, street directory) | **downloaded** (`mietcheck reference download`) | 2026 parsed (189 cells). Older editions use a grid layout, parser pending. |
| ODIS PLZ | https://daten.odis-berlin.de/de/dataset/plz/ | 200 ok | |
| Nominatim | https://nominatim.openstreetmap.org/ | 200 ok | Max 1 req/s, cache. |
| Bundesbank SDMX | https://api.statistiken.bundesbank.de/rest/data/BBIM1/... | 200 ok (CSV) | Mortgage rates. |

## Historic data (backup / longitudinal)

| Source | Access | Status | Notes |
|---|---|---|---|
| RWI-GEO-RED Campus File (FDZ Ruhr) | Download after accepting terms | site 200 ok; not yet downloaded | ImmoScout24 listings. Panel: 15 largest cities incl. Berlin, long period. Cross-section v7: all Germany 2025. PLZ-level location. Teaching/master-thesis use allowed; no raw redistribution. |
| Wayback Machine – ImmoScout Berlin rental **search pages** | CDX + `id_` snapshots | **collecting** (`mietcheck historic run`) | Distinct 200 captures of `/Suche/S-T/Wohnung-Miete/Berlin/Berlin*`: 2011: 762, 2012: 2,947, 2013: 1,215, 2014: 3,330, 2015: 5,272, 2016: 2,668, 2017–2023: ~100. 20 listings per page: Kaltmiete, m², rooms, street address, tags (Balkon, EBK …). Three layouts (≤2013, 2014–15, 2016) each have a parser. Covers the introduction of the Berlin Mietpreisbremse (1 June 2015). |
| Wayback Machine – ImmoScout exposés | CDX | not usable | Captures since 2023 share one digest (~3.5 KB) = archived bot-challenge page. |
| Wayback Machine – Kleinanzeigen / Immowelt search | CDX | too sparse | < 120 captures per year → not collected. |

## Geo match quality (snapshot 2026-10-17, 6,146 listings)

| Portal | exact address | Wohnlage uniquely known |
|---|---|---|
| ImmoScout (with exposé) | 80 % | 86 % |
| ImmoScout (search only) | 75 % | 82 % |
| inberlinwohnen | 98 % | 100 % |
| Kleinanzeigen (with detail) | 50 % | 62 % |
| all | – | 76 % |

Within one street + PLZ the Wohnlage is unique for 90 % of streets; within a PLZ only for 20 %.
Listings with hidden house numbers keep the street-level set (no snapping of approximate
portal coordinates).
