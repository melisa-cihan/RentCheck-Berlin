# Decisions

## 2026-10-17 – No Kaggle data
Kaggle datasets are not used as a source (grading criterion: own data acquisition).

## 2026-10-17 – ImmoScout24 via mobile API (approved by project owner)
Plain web requests get 401. We use the undocumented mobile API route found by Fredy, which
requires the app's User-Agent. Approved by the project owner as research use: low request rate,
contact data stripped before storage, raw listings never published, results only aggregated.

## 2026-10-17 – No bot-protection workarounds
Immowelt exposés/paging (DataDome) and WG-Gesucht (captcha) are not worked around: no captcha
solving, no headless-browser evasion, no residential proxies. Immowelt is limited to its
server-rendered first page.

## 2026-10-17 – Own Python collector instead of running Fredy
Fredy (Node, Puppeteer) is used as a reference for endpoints and page structure, not deployed.
Reasons: one language/codebase to test and grade, no headless browser on the cluster, full
control over stored fields and personal-data removal, storage of time series (first/last seen,
summary changes) that Fredy does not keep.

## 2026-10-17 – Collection cadence
Per portal, in its own thread: incremental crawl every 15 min (newest pages until a page has no
new listing), full sweep every 6 h (refreshes `last_seen` for time-on-market), 120 detail pages
per cycle. Random 2–6 s delay between requests per portal.

## 2026-10-17 – Personal data
Agent/landlord names, phone numbers, e-mails and publisher names are dropped in the adapters.
ImmoScout customer ids are replaced by a salted hash (`landlord_hash`) so listings of the same
landlord can be grouped without storing the identity. No contact e-mail in the User-Agent unless
`MIETCHECK_CONTACT_EMAIL` is set.

## 2026-10-17 – Mietspiegel engine modelling choices
- Source of truth: brochure "Berliner Mietspiegel 2026" (Stand 05/2026); table parsed to
  `data/reference/mietspiegel_2026.csv` (189 cells, checked by tests against printed values and
  the brochure's worked examples), Orientierungshilfe hand-transcribed to
  `data/reference/spanneneinordnung_2026.yaml` with page references.
- Unknown inputs are never imputed. Unknown Wohnlage, region (Ost/West), construction year
  range and every unknown feature widen the OVM interval; the interval bounds are the most
  tenant-friendly and most landlord-friendly placements.
- Feature validity by construction period is evaluated against the period of the table row
  (e.g. "gilt nicht ab 2010" → only rows whose period ends before 2010).
- Insulation/heating item and energy-value items of the same direction are alternatives
  (section 10.4 A) and count as the better of the two options.
- "Wendewohnungen" (GDR-financed, construction started before 3 Oct 1990): when unknown, a flat
  in the East completed 1991–1993 may belong to "1973 bis 1990 Ost" or "1991 bis 2001"; both
  cells are considered. The cut-off year 1993 is our assumption.
- Reduced-equipment deduction (−0.33 €/m², section 9.4) is applied to the lower bound when
  full equipment is unknown and to both bounds when it is known to be missing.
- Construction year 2014: Mietpreisbremse new-build exemption (first use after 1 Oct 2014)
  cannot be decided → classified "not assessable".

## 2026-10-18 – Immowelt collection disabled
The only reachable Immowelt page (server-rendered first page) is ordered by relevance, not date:
over 16 h it returned the same 30 listings and nothing new, while later pages and exposés are
behind DataDome. The adapter stays in the code; the 30 collected listings stay in the database.
