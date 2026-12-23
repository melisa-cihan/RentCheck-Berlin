# Legal and ethical notes

This project collects publicly visible rental listings for a non-commercial university project
(BHT Berlin, *Applications 2: Urban Technologies*) and a possible Master thesis. It is not legal
advice and does not make claims about individual landlords.

## Collection

- **Only public data.** Search and detail pages that anyone can open without an account. No
  login, no paywall, no contact forms.
- **No circumvention of technical barriers.** Where a portal blocks automated access
  (WG-Gesucht captcha, Immowelt DataDome beyond the first search page, ImmoScout web pages),
  collection of that source stopped (`docs/decisions.md`, "No bot-protection workarounds").
  ImmoScout listings come from the public endpoints of its mobile app; the project owner
  approved this access route.
- **Polite rate.** One request at a time per portal, random pauses of several seconds, back-off
  on errors. HTML portals get a User-Agent that names the university project (plus a contact
  address when configured); the ImmoScout mobile endpoints require the app's own User-Agent.
  A 15-minute cycle per portal sees every new listing without re-downloading unchanged ones; each
  detail page is fetched once.
- **Text and data mining.** § 44b UrhG allows reproductions of lawfully accessible works for text
  and data mining unless the rights holder reserved this in machine-readable form; § 60d UrhG
  covers scientific research. Raw listing texts stay on the cluster and the developer's machine;
  they are never published, committed or redistributed (the Git history was rewritten once to
  remove a file with listing texts).
- **Historic data.** Archived search pages from the Internet Archive's Wayback Machine, fetched
  at a low rate. The RWI-GEO-RED campus file, if used, falls under its own licence (teaching and
  thesis use, no redistribution).

## Personal data (GDPR)

- Adapters drop names, phone numbers, e-mail addresses and contact persons **before** anything is
  stored (`collector/adapters/*`). Landlords are reduced to a type (private / commercial /
  state-owned) and a salted, truncated SHA-256 hash of the provider id, which is needed only to
  count listings per provider; it is never shown.
- Addresses are used to find the Wohnlage and are shown only as street and district in the app.
  Flats of private landlords are not singled out anywhere.
- Legal basis: Art. 6 (1) (e)/(f) and Art. 89 GDPR (scientific research, public interest in rent
  regulation), with data minimisation and pseudonymisation as safeguards.

## Interpretation of results

- An asking rent above the limit is **not** proof of an unlawful rent. Unobservable exemptions
  apply: previous rent (§ 556e BGB), comprehensive modernisation, new build first let after
  1 October 2014 (§ 556f BGB), furniture surcharges, temporary use (§ 549 (2) BGB). The app
  therefore speaks of *likely* over the limit and shows the uncertainty.
- "Wucher-Schwelle" (> 150 %) is a price threshold only; rent usury (§ 291 StGB) additionally
  requires exploiting a predicament, which listings cannot show.
- Listings are not concluded leases. Expensive flats may stay online longer (selection bias);
  numbers are shares of *offers*, not of tenancies.
- The rent check for users is an orientation based on the Mietspiegel and its Orientierungshilfe
  (which is not part of the qualified Mietspiegel); it points users to tenant advice
  (Berliner Mieterverein, bezirkliche Mieterberatung).

## Responsible publication

- Aggregates (district, category, portal) only; no ranking of individual landlords or listings.
- The app links to the original listing so every assessment can be checked, but shows no
  personal data.
- Methods, assumptions and limitations are documented (`docs/methodology.md`) so the customer
  can judge the reliability.
