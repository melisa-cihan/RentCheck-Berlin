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
