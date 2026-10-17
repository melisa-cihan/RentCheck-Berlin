"""Fields that are hand-labelled and how labels are stored."""

from __future__ import annotations

import csv
from pathlib import Path

LABEL_FIELDS: dict[str, str] = {
    "furnished": "Möbliert / teilmöbliert vermietet",
    "temporary": "Befristet / Zwischenmiete / auf Zeit",
    "swap": "Wohnungstausch-Angebot",
    "wg_room": "Nur ein WG-Zimmer",
    "wbs_required": "WBS erforderlich",
    "first_occupancy": "Erstbezug",
    "comprehensive_modernisation": "Umfassend modernisiert / kernsaniert",
    "kue_einbaukueche": "Einbauküche (Ober-/Unterschränke, Herd, Spüle)",
    "whg_kein_balkon": "KEIN Balkon / Terrasse / Loggia",
    "whg_hochwertiger_boden": "Hochwertiger Boden (Parkett, Naturstein, Fliesen) in Wohnräumen",
    "whg_stuck": "Stuck / aufwändige Decken- oder Wandverkleidung",
    "whg_fussbodenheizung": "Überwiegend Fußbodenheizung",
    "bad_separate_dusche": "Badewanne UND separate Dusche",
    "bad_zweites_wc": "Zweites WC / Gäste-WC / Bad und WC getrennt",
}
YEAR_FIELD = "year_built"
VALUES = {"ja": True, "nein": False, "": None}
COLUMNS = ["portal", "listing_id", "annotator", "labelled_at", *LABEL_FIELDS, YEAR_FIELD]


def read_labels(path: Path) -> dict[tuple[str, str], dict[str, str]]:
    """Existing labels keyed by (portal, listing_id)."""
    if not path.exists():
        return {}
    with path.open(encoding="utf-8") as fh:
        return {(r["portal"], r["listing_id"]): r for r in csv.DictReader(fh)}


def write_labels(path: Path, labels: dict[tuple[str, str], dict[str, str]]) -> None:
    """Rewrite the label file (small; atomic replace)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    with tmp.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=COLUMNS)
        writer.writeheader()
        for row in labels.values():
            writer.writerow({c: row.get(c, "") for c in COLUMNS})
    tmp.replace(path)
