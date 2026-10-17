from pathlib import Path

import pytest

from mietcheck.reference.loader import load_orientierungshilfe
from mietcheck.validation.abfrageservice import (
    AbfrageClient,
    OfficialCase,
    _full_equipment_link,
    feature_field_names,
)

REFERENCE = Path(__file__).resolve().parents[2] / "data" / "reference"
SEARCH = """
<ul class="list--ruler">
 <li><h4>Karl-Marx-Allee <span>(Friedrichshain-Kreuzberg)</span></h4><ul>
   <li><a href="../skript/save.php?qact=svstraw&amp;strt=1&amp;sid=13">ungerade Hausnummern von 53 bis 91B</a></li>
   <li><a href="../skript/save.php?qact=svstraw&amp;strt=2&amp;sid=13">gerade Hausnummern von 54 bis 104</a></li>
 </ul></li>
 <li><h4>Karl-Marx-Allee <span>(Mitte)</span></h4><ul>
   <li><a href="../skript/save.php?qact=svstraw&amp;strt=3&amp;sid=13">gerade Hausnummern von 4 bis 52</a></li>
 </ul></li>
 <li><h4>Heilmannring <span>(Charlottenbrg-Wilmersdorf)</span></h4><ul>
   <li><a href="../skript/save.php?qact=svstraw&amp;strt=4&amp;sid=13">alle Hausnummern</a></li>
 </ul></li>
</ul>
"""


def _case(street: str, number: int, bezirk: str) -> OfficialCase:
    return OfficialCase(
        street=street, number=number, bezirk=bezirk, period="bis 1918", area_m2=50, features=[]
    )


@pytest.mark.parametrize(
    ("street", "number", "bezirk", "strt"),
    [
        ("Karl-Marx-Allee", 60, "Friedrichshain-Kreuzberg", "2"),
        ("Karl-Marx-Allee", 61, "Friedrichshain-Kreuzberg", "1"),
        ("Karl-Marx-Allee", 10, "Mitte", "3"),
        ("Heilmannring", 30, "Charlottenburg-Wilmersdorf", "4"),
    ],
)
def test_segment_selection(street: str, number: int, bezirk: str, strt: str) -> None:
    link = AbfrageClient._segment_link(SEARCH, _case(street, number, bezirk))
    assert f"strt={strt}&" in link


def test_unknown_segment_raises() -> None:
    with pytest.raises(LookupError):
        AbfrageClient._segment_link(SEARCH, _case("Karl-Marx-Allee", 200, "Mitte"))


def test_cell_parsing_and_checklist_link() -> None:
    page = """<p>Ausstattung 1: ohne SH 50 m² 5,80 7,68 11,00 Ausstattung 2: mit SH, Bad und IWC
      50 m² bis unter 55 m² 6,13 8,01 11,33</p><a href="merkmale_11.shtml?sid=13">x</a>
      <a href="merkmale_10.shtml?sid=13">y</a> Stadtgebiet: Berlin West Wohnlage: Einfach"""
    assert AbfrageClient._parse_cell(page) == (6.13, 8.01, 11.33, "einfach", "West")
    assert _full_equipment_link(page) == "merkmale_10.shtml?sid=13"


def test_feature_field_mapping_follows_form_order() -> None:
    hilfe = load_orientierungshilfe(REFERENCE / "spanneneinordnung_2026.yaml")
    names = []
    for number, group in enumerate(hilfe.groups.values(), start=1):
        for sign, features in (("N", group.minus), ("P", group.plus)):
            regular = [f for f in features if f.kind != "energy" and not f.exclusive_with]
            names += [f"{sign}_{number}_{i}" for i in range(len(regular))]
    page = "".join(f'<input type="checkbox" name="{n}">' for n in names)
    mapping = feature_field_names(page, hilfe)
    assert mapping["bad_kein_hwb"] == "N_1_0"
    assert mapping["umf_garten"].startswith("P_5_")
    assert len(mapping) == len(names)
