# Website guide

What each page of the web app shows and how to read it. The site itself keeps its texts short;
the full explanations live here. How the numbers are calculated: [methodology.md](methodology.md)
(also shown on the page *Methodik*). Live figures are not repeated here because they change with
every data sync.

## Terms used on every page

| Term on the site | Meaning |
|---|---|
| Ortsübliche Vergleichsmiete | local comparative rent according to the Berliner Mietspiegel 2026 |
| Grenze / Mietpreisbremse | 110 % of the local comparative rent (§ 556d BGB) |
| wahrscheinlich über Grenze | probability that the rent is above the cap ≥ 90 % |
| unklar | probability between 10 % and 90 % |
| wahrscheinlich zulässig | probability ≤ 10 % |
| regulär | unfurnished and permanent, with a known net cold rent |
| möbliert / befristet | shown separately, because furniture surcharges or legal exemptions may apply |
| Wohnung vs. Inserat | one flat can appear in several listings; duplicates are merged, so a flat counts once |

"Likely over the cap" does not mean "illegal": a higher previous rent or a comprehensive
modernisation can justify the rent, and neither can be checked from a listing.

## Start (`/`)

- **Rent check form**: starts the rent check with the visitor's own flat. The entries stay in the
  browser tab and are not written into the address of the page. To calculate the result, they are
  sent to the project's API.
- **Facade with 100 windows**: one window stands for one of 100 assessed regular flats. Red = likely
  over the cap, half filled = unclear, empty = likely compliant.
- **Key figures**: median excess per month (only flats likely over the cap), number of listings and
  of flats after merging duplicates, and the median ratio of asking rent to comparative rent
  (allowed: 1.1).
- **Was der Markt zeigt**: the research questions, each with its main comparison and a link to the
  full analysis.
- **Einordnung nach Kategorie**: the three classes for regular, furnished and temporary flats. The
  number on the right is the share likely over the cap.
- **Neue Wohnungen pro Tag**: the first day contains everything that was already online when the
  collection started.
- **Wie vollständig sind die Daten?**: collection gaps, precision of the location match and the
  reasons why listings were excluded.

## Mietcheck (`/mietcheck`)

Question: what is the highest permitted rent for this flat?

- **Input**: address, floor area, construction year, net cold rent and, optionally, the energy value.
  The result updates with every change. An example flat is filled in at the start.
- **Features (Orientierungshilfe)**: tick only what applies. Not ticked means *unknown*, and unknown
  features widen the range. The switch "Alle nicht gewählten Merkmale treffen nicht zu" treats them
  as absent and gives a narrower range.
- **Verdict**:

| Verdict | Meaning |
|---|---|
| Über der Grenze, auch im günstigsten Fall für den Vermieter | above the cap even with the highest possible comparative rent; the amount shown is the minimum excess per month |
| Möglicherweise über der Grenze | depends on the unknown features; the probability is shown |
| Zulässig, auch im ungünstigsten Fall für den Vermieter | below the cap even with the lowest possible comparative rent |
| Nicht bewertbar | no assessment possible; the reason is given |

- **Scale**: light bar = strict range with all unknowns open, dark bar = middle 80 % of the estimate,
  line = cap based on the median estimate, dot = the rent entered.
- **New buildings**: flats first used after 1 October 2014 are exempt from the Mietpreisbremse
  (§ 556f BGB). Their values are for orientation only.
- **Limits**: the Orientierungshilfe is not part of the qualified Mietspiegel. The probability
  estimates unknown features from how often they appear in Berlin listings. This is not legal
  advice; in case of doubt, ask a tenants' advice service.

## Karte (`/karte`)

Question: where are asking rents above the cap most often?

- Two levels: 12 districts (Bezirke) and 143 LOR district regions (Bezirksregionen).
- Two values: the share of flats likely over the cap, or the median ratio of asking rent to
  comparative rent.
- Areas with fewer than 8 assessed flats are grey and not ranked, because a share would be
  misleading.
- Clicking an area opens its details and a link to its flats.
- In light mode darker means a higher value; in dark mode lighter means a higher value.

## Wohnungen (`/explorer`)

All assessed flats, one row per flat after merging duplicates, as a table or as cards. They can be
filtered by class, category, portal, district, size and rooms, sorted, and downloaded as CSV. A
click on a flat shows all details and how its assessment came about.

## Analysen (`/insights`)

| Section | What it shows | How to read it |
|---|---|---|
| Wer | share likely over the cap by landlord type, category, portal and size | only groups with at least 15 flats |
| Wie weit | distribution of asking rent / comparative rent | lines at 1.1 (cap) and 1.5 (price threshold used for usury, § 291 StGB, which also requires exploiting a predicament); values from 4 are in the last bin |
| Wo | share by district, regular flats | smaller areas are on the map |
| Warum | hedonic model and SHAP values | see below |
| Seit wann | ImmoScout24 asking rents since 2011, from archived search pages | asking rents, not contract rents; no data between 2016 and 2026 |
| Wie lange | days until a listing disappears (Kaplan-Meier), and Mietspiegel 2024 vs 2026 | preliminary; flats already online on the first day are excluded |

**Reading the model section.** The model explains the ratio of asking rent to comparative rent.
Location class, building age and size are already priced into the comparative rent, so the model
describes what goes *beyond* the Mietspiegel.

- *R² räumlich* is measured on districts the model has never seen and is the honest value. *R²
  zufällig* is higher because neighbouring flats end up in both training and test data.
- Gradient boosting is compared with a linear model and with always predicting the mean. It is worth
  its complexity only because it also beats the linear model on unseen districts.
- The *SHAP value* of a feature says how much it moves the prediction: to the right raises the ratio,
  to the left lowers it. These are associations, not causes.

## Methodik (`/methodik`)

Shows [methodology.md](methodology.md) directly from the repository, so page and document are always
identical.
