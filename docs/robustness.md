# Robustness and error analysis

How far can the main results be trusted, and where do errors come from? `mietcheck robustness`
recalculates sections 1, 2 and the first table of section 5 (`analysis/robustness.py`, about 20
seconds). Data: 41,545 listings from 17 October to 23 December 2026. The main result uses the 5,566
assessed regular flats first seen up to 16 December.

## 1. Main result: 57 % likely over the limit

**Sampling.** Flats in one building or from one landlord resemble each other, so whole buildings or
landlords are resampled (bootstrap, 4,000 draws).

| Resampled unit | 95 % interval |
|---|---|
| Buildings | 55–58 % |
| Landlords | 48–66 % |

The second interval is wide because a few large landlords offer many flats.

**Assumptions.** One change at a time:

| Change | Likely over |
|---|---|
| **As published** (P ≥ 90 %) | **57 %** |
| P ≥ 80 % / P ≥ 95 % | 61 % / 55 % |
| Over the limit even in the landlord's best case | 54 % |
| Features the listing does not mention are twice / half as common | 54 % / 65 % |
| Every hidden flaw exists in 10 % of flats | 66 % |
| Features the listing does not mention do not exist (extreme case) | 85 % |
| Portal fields only, no text reading | 58 % |
| Text reading as wrong as measured in the evaluation | 57 % |
| Without flats described as comprehensively modernised (possibly exempt) | 52 % |
| Also without first occupancy after refurbishment | 51 % |
| Exact address only | 55 % |
| All listings until 23 December | 57 % |

**Reading.** Apart from the extreme case, the share stays between 51 % and 66 %. The assumption that
matters most is how common unmentioned features are; the published value favours the landlord. Text
reading hardly changes the share, but it lowers the number of unclear cases.

**Who is counted** matters more than the method: 66 % without state-owned landlords, 53 % among
newly advertised flats, 76 % among flats that were already online on the first day (expensive flats
stay online longer). 44 % are more than 20 % above the comparative rent.

## 2. Time on market: the difference is not chance

ImmoScout24, 2,268 flats likely over the limit and 774 compliant ones.

| Comparison | Median days online (over / compliant) | Relative rate of going offline | p (log-rank) |
|---|---|---|---|
| All flats | 9.8 / 1.9 | 0.51 | < 0.001 |
| Within the same landlord | – | 0.69 | < 0.001 |
| Within the same district and size class | – | 0.46 | < 0.001 |
| Private landlords only | 12.2 / 7.8 | 0.66 | 0.003 |

The medians differ by 7.9 days (95 % interval 5.0–10.2, landlords resampled). A rate of 0.51 means
that flats over the limit go offline about half as fast. Within the same landlord the gap is
smaller, so part of it reflects who lets the flat. The test shows an association, not a cause, and
"offline" does not prove that a flat was let.

## 3. Duplicates: an error that changed the main result

A random sample of 40 merged pairs showed that 20 were different flats. The cause was a programming
error: listings without a postcode shifted the row numbers, so flats from different postcodes were
compared and real duplicates were missed. State-owned flats offered on both inberlinwohnen and
ImmoScout24 were therefore counted twice.

| | Before | Corrected |
|---|---|---|
| Distinct flats (up to 16 December) | 38,094 | 30,522 |
| Assessed regular flats | 7,255 | 5,566 |
| Likely over the limit | 52 % | **57 %** |

The overshoot model changed as well: with state-owned flats labelled correctly, the landlord type is
its fourth-strongest driver; before, it added almost nothing.

The correction also requires the same floor (when both listings state it) and a similar title when
a street is missing. In a new sample of 40 pairs none was clearly wrong; five were unclear, mostly
identical small units in large buildings. For three large landlords on ImmoScout24, 95–99 % of the
listings now match an entry on inberlinwohnen.

## 4. Addresses: rare errors without effect

- Random sample of 40 assessed flats: street, postcode and district correct in all 40.
- 15,007 listings with an exact address also carry coordinates from the portal. The official
  address of 1.1 % lies more than 250 m away; the location class agrees for more than 99 %.
- Cause of most errors: a street name that exists twice in Berlin, combined with a postcode that
  does not match (0.5 % of the exact addresses end up in another district).
- Without the 28 affected flats the main result stays at 57 %.

## 5. Flats without a construction year

3,018 regular flats give no hint about their age, so it is unknown whether the rent limit applies.
Does the exact period matter once a building is known to be old enough?

| Verdict for every possible period | Built until 2013 | Built until 2009 |
|---|---|---|
| Always over the limit | 46 % | 67 % |
| Always compliant | 6 % | 6 % |
| Partly unclear | 20 % | 16 % |
| Verdict flips | 28 % | 11 % |

For almost three quarters it is enough to know that the building dates from before 2010. The year
can be looked up for 511 flats (89 in another listing of the same flat, 422 from another flat in the
building); 1,313 have an exact address but no such hint.

Location alone is a weak substitute. "Same as the nearest building" (until 2013 or newer) is right
for 82 % of buildings with a known year, but only for 75 % of the 419 flats whose listing omits it. When
it says "old" for these flats, it is right in 62 % of cases.

## Limits of this analysis

- The samples in sections 3 and 4 were reviewed with AI assistance, not by independent reviewers.
- Landlord identity is known for ImmoScout24 only; elsewhere the building is used instead.
- Still open: errors of the overshoot model by flat type, and tests of the landlord and district
  differences.
