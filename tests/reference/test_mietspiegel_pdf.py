from mietcheck.reference.mietspiegel_pdf import parse_lines

LINES = [
    "9.1 Mietspiegeltabelle 2026 – einfache Wohnlage",
    "Zeile Bezugsfertigkeit Wohnfläche untere Spanne Mittelwert obere Spanne",
    "1 bis 1918 bis unter 35 m² 6,53 € 9,58 € 13,43 €",
    "2 35 m² bis unter 40 m² 7,06 € 10,04 € 14,21 €",
    "43 1973 bis 1990 Ost* bis unter 40 m² 6,82 € 7,78 € 9,01 €",
    "47 1991 bis 2001** bis unter 55 m² 7,05 € 9,07 € 10,93 €",
    "63 2010 bis 2015 alle Wohnflächen 7,50 € 10,38 € 15,91 €",
    "9.2 Mietspiegeltabelle 2026 – mittlere Wohnlage (Fortsetzung)",
    "68 Bis 1918 bis unter 35 m² 8,07 € 11,05 € 14,35 €",
    "77 ab 120 m² 5,75 € 7,56 € 11,21 €",
    "Fortsetzung nächste Seite",
]


def test_parse_lines_handles_all_line_variants() -> None:
    rows = {r.row: r for r in parse_lines(LINES, 2026)}

    assert sorted(rows) == [1, 2, 43, 47, 63, 68, 77]
    assert rows[2].period == "bis 1918" and rows[2].area_from == 35 and rows[2].area_to == 40
    assert rows[43].period == "1973 bis 1990 Ost" and rows[43].footnote == "*"
    assert rows[47].footnote == "**" and rows[47].region is None
    assert rows[63].area_from == 0 and rows[63].area_to is None
    assert rows[68].wohnlage == "mittel" and rows[68].period == "bis 1918"
    assert rows[77].area_from == 120 and rows[77].area_to is None
    assert (rows[1].lower, rows[1].mean, rows[1].upper) == (6.53, 9.58, 13.43)


def test_rows_before_a_heading_are_ignored() -> None:
    assert parse_lines(["1 bis 1918 bis unter 35 m² 6,53 € 9,58 € 13,43 €"], 2026) == []
