"""Client for the official online Mietspiegel query (mietspiegel.berlin.de/mietspiegelabfrage).

The service is a multi-step PHP form: street search -> street segment -> construction period
and size -> intermediate result (table cell) -> Orientierungshilfe checkboxes -> OVM.
Used only to validate our engine on a small number of cases.
"""

from __future__ import annotations

import html
import random
import re
from typing import Any

from pydantic import BaseModel
from selectolax.lexbor import LexborHTMLParser

from mietcheck.collector.http import PoliteClient
from mietcheck.domain.orientierungshilfe import Orientierungshilfe

BASE = "https://mietspiegel.berlin.de/mietspiegel"
SAVE = BASE + "/skript/save.php?sid=13"
PERIOD_OPTIONS = {
    "bis 1918": "1",
    "1919 bis 1949": "2",
    "1950 bis 1964": "3",
    "1965 bis 1972": "4",
    "1973 bis 1985 West": "5",
    "1986 bis 1990 West": "6",
    "1973 bis 1990 Ost": "7",
    "1991 bis 2001": "8",
    "2002 bis 2009": "9",
    "2010 bis 2015": "10",
    "2016 bis 2019": "11",
    "2020 bis 2024": "12",
}
# Radio group for insulation/energy in group 4, value -> our feature ids set to True.
ENERGY_OPTIONS: dict[str, list[str]] = {
    "0,D_4_9": [],
    "-1,N_4_1": ["geb_waermedaemmung_unzureichend"],
    "-1,N_4_2": ["geb_energie_gt_145"],
    "-2,N_4_3": ["geb_energie_gt_145", "geb_energie_gt_195"],
    "-3,N_4_4": ["geb_energie_gt_145", "geb_energie_gt_195", "geb_energie_gt_235"],
    "1,P_4_5": ["geb_waermedaemmung_zusaetzlich"],
    "1,P_4_6": ["geb_energie_lt_120"],
    "2,P_4_7": ["geb_energie_lt_120", "geb_energie_lt_100"],
    "3,P_4_8": ["geb_energie_lt_120", "geb_energie_lt_100", "geb_energie_lt_80"],
}
GROUP_NUMBERS = {"bad": 1, "kueche": 2, "wohnung": 3, "gebaeude": 4, "wohnumfeld": 5}
_SEGMENT = re.compile(
    r"(?P<parity>alle|gerade|ungerade) Hausnummern(?: von (?P<lo>\d+)\w* bis (?P<hi>\d+))?"
)
_EURO = re.compile(r"(\d+,\d{2})")
_RESULT = re.compile(r"Vergleichsmiete um\s*(\d+,\d{2})\s*Euro/m²")


class OfficialCase(BaseModel):
    """One flat to query."""

    street: str
    number: int
    bezirk: str
    period: str
    area_m2: float
    features: list[str]  # our Orientierungshilfe ids (checkboxes)
    energy_option: str = "0,D_4_9"


class OfficialResult(BaseModel):
    """What the official service returned."""

    wohnlage: str
    region: str
    lower: float
    mean: float
    upper: float
    ovm: float


def _euro(text: str) -> float:
    return float(text.replace(",", "."))


def feature_field_names(page_html: str, hilfe: Orientierungshilfe) -> dict[str, str]:
    """Map our feature ids to the form's checkbox names (same order per group and sign)."""
    tree = LexborHTMLParser(page_html)
    names = [i.attributes.get("name") or "" for i in tree.css('input[type="checkbox"]')]
    mapping: dict[str, str] = {}
    for group_id, group in hilfe.groups.items():
        number = GROUP_NUMBERS[group_id]
        for sign, features in (("N", group.minus), ("P", group.plus)):
            fields = [n for n in names if n.startswith(f"{sign}_{number}_")]
            regular = [f for f in features if f.kind != "energy" and not f.exclusive_with]
            if len(fields) != len(regular):
                raise ValueError(f"form has {len(fields)} {sign}-fields in group {group_id}")
            mapping.update({f.id: name for f, name in zip(regular, fields, strict=True)})
    return mapping


class AbfrageClient:
    """Walks the official query form for one case at a time."""

    def __init__(self, client: PoliteClient, hilfe: Orientierungshilfe) -> None:
        self._client = client
        self._hilfe = hilfe

    def query(self, case: OfficialCase) -> OfficialResult:
        """Run the full form flow and return cell and OVM."""
        search = self._client.post(SAVE, data={"qstrasse": case.street, "qact": "svstr"}).text
        self._client.get(BASE + "/" + self._segment_link(search, case).removeprefix("../"))
        cell_page = self._client.post(
            SAVE,
            data={
                "qyear": PERIOD_OPTIONS[case.period],
                "realsize": f"{case.area_m2:.2f}".replace(".", ","),
                "qact": "svyas",
            },
        ).text
        lower, mean, upper, wohnlage, region = self._parse_cell(cell_page)
        form = self._client.get(BASE + "/de/" + _full_equipment_link(cell_page)).text
        fields = feature_field_names(form, self._hilfe)
        data = {fields[f]: "on" for f in case.features}
        data.update({"E_4_energie": case.energy_option, "qact": "svmm", "qprint": "false"})
        result = self._client.post(SAVE, data=data).text
        match = _RESULT.search(LexborHTMLParser(result).text(separator=" "))
        if not match:
            raise ValueError("no OVM in official result page")
        return OfficialResult(
            wohnlage=wohnlage,
            region=region,
            lower=lower,
            mean=mean,
            upper=upper,
            ovm=_euro(match.group(1)),
        )

    @staticmethod
    def _segment_link(page: str, case: OfficialCase) -> str:
        tree = LexborHTMLParser(page)
        items = []
        for item in tree.css("ul.list--ruler > li"):
            heading = item.css_first("h4")
            title = " ".join((heading.text(separator=" ") if heading else "").split())
            if title.split("(")[0].strip() == case.street:
                items.append((title, item))
        # District names are sometimes abbreviated ("Charlottenbrg-Wilmersdorf").
        if len(items) > 1:
            items = [(t, i) for t, i in items if case.bezirk[:6] in t] or items
        for _, item in items:
            for link in item.css("a"):
                segment = _SEGMENT.search(link.text())
                if segment and _covers(segment, case.number):
                    return html.unescape(link.attributes.get("href") or "")
        raise LookupError(f"no segment for {case.street} {case.number} ({case.bezirk})")

    @staticmethod
    def _parse_cell(page: str) -> tuple[float, float, float, str, str]:
        text = " ".join(LexborHTMLParser(page).text(separator=" ").split())
        full = text.split("mit SH, Bad und IWC", 1)[1]
        lower, mean, upper = (_euro(v) for v in _EURO.findall(full)[:3])
        wohnlage = re.search(r"Wohnlage:\s*(\w+)", text)
        region = re.search(r"Stadtgebiet:\s*Berlin (\w+)", text)
        return (
            lower,
            mean,
            upper,
            wohnlage.group(1).lower() if wohnlage else "",
            region.group(1) if region else "",
        )


def _full_equipment_link(page: str) -> str:
    """Link to the checklist for full equipment (the last cell link on the page)."""
    links = [
        a.attributes.get("href") or ""
        for a in LexborHTMLParser(page).css("a")
        if re.match(r"merkmale_\d+\.shtml", a.attributes.get("href") or "")
    ]
    if not links:
        raise ValueError("no Mietspiegel cell link in intermediate result")
    return links[-1]


def _covers(segment: re.Match[str], number: int) -> bool:
    parity = segment.group("parity")
    if parity == "gerade" and number % 2:
        return False
    if parity == "ungerade" and not number % 2:
        return False
    if segment.group("lo") is None:
        return True
    return int(segment.group("lo")) <= number <= int(segment.group("hi"))


# --- validation run ------------------------------------------------------------------------

WEST_ONLY = {"1973 bis 1985 West", "1986 bis 1990 West"}
EAST_ONLY = {"1973 bis 1990 Ost"}
PERIOD_YEARS = {
    "bis 1918": 1905,
    "1919 bis 1949": 1930,
    "1950 bis 1964": 1958,
    "1965 bis 1972": 1969,
    "1973 bis 1985 West": 1978,
    "1986 bis 1990 West": 1988,
    "1973 bis 1990 Ost": 1980,
    "1991 bis 2001": 1996,
    "2002 bis 2009": 2005,
    "2010 bis 2015": 2012,
    "2016 bis 2019": 2017,
    "2020 bis 2024": 2022,
}


def sample_cases(
    addresses: Any, hilfe: Orientierungshilfe, n: int, seed: int = 7
) -> list[OfficialCase]:
    """Draw diverse cases: addresses stratified by Wohnlage x region, random flat details."""
    rng = random.Random(seed)
    regular = [
        f.id
        for g in hilfe.groups.values()
        for f in (*g.minus, *g.plus)
        if f.kind != "energy" and not f.exclusive_with
    ]
    strata = addresses.groupby(["wol", "stadtteil"])
    per_stratum = max(1, n // strata.ngroups)
    cases = []
    for (_, region), group in strata:
        for _, row in group.sample(per_stratum, random_state=rng.randint(0, 10**6)).iterrows():
            periods = [
                p
                for p in PERIOD_OPTIONS
                if not (region == "Ost" and p in WEST_ONLY)
                and not (region == "West" and p in EAST_ONLY)
            ]
            cases.append(
                OfficialCase(
                    street=row["strasse"],
                    number=int(re.match(r"\d+", row["hnr"]).group()),  # type: ignore[union-attr]
                    bezirk=row["bezname"],
                    period=rng.choice(periods),
                    area_m2=round(rng.uniform(25, 140), 1),
                    features=sorted(rng.sample(regular, rng.randint(0, 12))),
                    energy_option=rng.choice(list(ENERGY_OPTIONS)),
                )
            )
    return cases
