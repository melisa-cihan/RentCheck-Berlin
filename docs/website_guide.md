# Website guide

What each page of the web app shows and how to read it. The site itself keeps its texts short;
the full explanations live here. How the numbers are calculated: [methodology.md](methodology.md)
(also shown on the page *Methodology*). Live figures are not repeated here because they change with
every data sync.

The product is called **RentCheck Berlin** (until December 2026: MietCheck Berlin). The repository,
the Python package and the cluster resources keep the technical name `mietcheck`.

The site is in English. Legal terms keep their German name in brackets where they first appear,
because they have no exact English equivalent. Street names and listing titles stay as published.
The API translates its labels in `src/mietcheck/api/english.py`.

## Terms used on every page

| Term on the site | German term | Meaning |
|---|---|---|
| local comparative rent | ortsübliche Vergleichsmiete | usual local rent according to the Berliner Mietspiegel 2026 |
| rent brake | Mietpreisbremse | 110 % of the local comparative rent (§ 556d BGB) |
| likely over the limit | wahrscheinlich über der Grenze | probability that the rent is above the limit ≥ 90 % |
| unclear | unklar | probability between 10 % and 90 % |
| likely compliant | wahrscheinlich zulässig | probability ≤ 10 % |
| regular | regulär | unfurnished and permanent, with a known net cold rent |
| furnished / temporary | möbliert / befristet | shown separately, because furniture surcharges or legal exemptions may apply |
| flat vs. listing | Wohnung / Inserat | one flat can appear in several listings; duplicates are merged, so a flat counts once |

"Likely over the limit" does not mean "illegal": a higher previous rent or a comprehensive
modernisation can justify the rent, and neither can be checked from a listing.

## Home (`/`)

- **Rent check form**: starts the rent check with the visitor's own flat. The entries stay in the
  browser tab and are not written into the address of the page. To calculate the result, they are
  sent to the project's API.
- **Facade with 100 windows**: one window stands for one of 100 assessed regular flats. Red = likely
  over the limit, half filled = unclear, empty = likely compliant.
- **Key figures**: median excess per month (only flats likely over the limit), number of listings and
  of flats after merging duplicates, and the median ratio of asking rent to comparative rent
  (allowed: 1.1).
- **What the market shows**: the research questions, each with its main comparison and a link to the
  full analysis.
- **Assessment by category**: the three classes for regular, furnished and temporary flats. The
  number on the right is the share likely over the limit.
- **New flats per day**: the first day contains everything that was already online when the
  collection started.
- **How complete are the data?**: collection gaps, precision of the location match and the
  reasons why listings were excluded.

## Rent check (`/rent-check`)

Question: what is the highest permitted rent for this flat?

- **Input**: address, floor area, construction year, net cold rent and, optionally, the energy value.
  The result updates with every change. An example flat is filled in at the start.
- **Features (Orientierungshilfe)**: tick only what applies. Not ticked means *unknown*, and unknown
  features widen the range. The switch "All features not selected do not apply" treats them
  as absent and gives a narrower range.
- **Verdict**:

| Verdict | Meaning |
|---|---|
| Over the limit, even in the best case for the landlord | above the limit even with the highest possible comparative rent; the amount shown is the minimum excess per month |
| Possibly over the limit | depends on the unknown features; the probability is shown |
| Compliant, even in the worst case for the landlord | below the limit even with the lowest possible comparative rent |
| The rent brake does not apply (new building) | built after 2014 and therefore exempt (§ 556f BGB); no limit and no excess are shown, the comparative rent is for orientation only |
| Depends on when the flat was first used | built in 2014: exempt if first used after 1 October 2014, otherwise the limit shown applies |
| Not assessable | no assessment possible; the reason is given |

- **Scale**: light bar = strict range with all unknowns open, dark bar = middle 80 % of the estimate,
  line = limit based on the median estimate, dot = the rent entered.
- **Two dates, two things**: the rent brake has applied in Berlin to *contracts* since June 2015. It
  does not cover *buildings* first used and rented out after 1 October 2014 (§ 556f BGB). A flat from
  1910 rented out today is covered, a flat from 2020 is not.
- **Not the Mietendeckel**: that Berlin law of 2020 was struck down by the Federal Constitutional
  Court in April 2021. The site therefore says *rent brake*, not *rent cap*.
- **Limits**: the Orientierungshilfe is not part of the qualified Mietspiegel. The probability
  estimates unknown features from how often they appear in Berlin listings. This is not legal
  advice; in case of doubt, ask a tenants' advice service.

## Map (`/map`)

Question: where are asking rents above the limit most often?

- Two levels: 12 districts (Bezirke) and 143 LOR district regions (Bezirksregionen).
- Two values: the share of flats likely over the limit, or the median ratio of asking rent to
  comparative rent.
- Areas with fewer than 8 assessed flats are grey and not ranked, because a share would be
  misleading.
- Clicking an area opens its details and a link to its flats.
- In light mode darker means a higher value; in dark mode lighter means a higher value.

## Flats (`/explorer`)

All assessed flats, one row per flat after merging duplicates, as a table or as cards. They can be
filtered by class, category, portal, district, size and rooms, sorted, and downloaded as CSV. A
click on a flat shows all details and how its assessment came about.

## Insights (`/insights`)

| Section | What it shows | How to read it |
|---|---|---|
| Who | share likely over the limit by landlord type, category, portal and size | only groups with at least 15 flats |
| How far | distribution of asking rent / comparative rent | lines at 1.1 (limit) and 1.5 (price threshold used for usury, § 291 StGB, which also requires exploiting a predicament); values from 4 are in the last bin |
| Where | share by district, regular flats | smaller areas are on the map |
| Why | hedonic model and SHAP values | see below |
| Since when | ImmoScout24 asking rents since 2011, from archived search pages | asking rents, not contract rents; no data between 2016 and 2026 |
| How long | days until a listing disappears (Kaplan-Meier), and Mietspiegel 2024 vs 2026 | preliminary; flats already online on the first day are excluded |

**Reading the model section.** The model explains the ratio of asking rent to comparative rent.
Location class, building age and size are already priced into the comparative rent, so the model
describes what goes *beyond* the Mietspiegel.

- *R² spatial* is measured on districts the model has never seen and is the honest value. *R²
  random* is higher because neighbouring flats end up in both training and test data.
- Gradient boosting is compared with a linear model and with always predicting the mean. It is worth
  its complexity only because it also beats the linear model on unseen districts.
- The *SHAP value* of a feature says how much it moves the prediction: to the right raises the ratio,
  to the left lowers it. These are associations, not causes.

## Methodology (`/methodology`)

Shows [methodology.md](methodology.md) directly from the repository, so page and document are always
identical.
