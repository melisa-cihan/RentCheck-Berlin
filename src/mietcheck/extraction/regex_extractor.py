"""Rule-based baseline extractor (German and English listing texts)."""

from __future__ import annotations

import re

from mietcheck.extraction.base import FeatureExtractor, TextFeatures

FLAGS: dict[str, re.Pattern[str]] = {
    "furnished": re.compile(r"\b(voll|teil)?möbliert|\bfurnished\b|\bmöblierung\b", re.IGNORECASE),
    "temporary": re.compile(
        r"\bbefristet|\bzwischenmiete|\bauf zeit\b|\btemporär|\bbis zum \d{1,2}\.\d{1,2}\.|"
        r"\bfür \d+\s*(monate|wochen)|\btemporary\b|\bsublet\b|\bshort[- ]term\b",
        re.IGNORECASE,
    ),
    "swap": re.compile(r"\btausch(wohnung|angebot)?\b|\bwohnungstausch|\bswap\b", re.IGNORECASE),
    "wg_room": re.compile(r"\bwg[- ]zimmer|\bzimmer in (einer )?wg\b|\bflatshare\b", re.IGNORECASE),
    "wbs_required": re.compile(
        r"\bwbs\b(?! nicht)|wohnberechtigungsschein (erforderlich|notwendig|nötig|benötigt)",
        re.IGNORECASE,
    ),
    "senior_housing": re.compile(r"\bsenioren(wohnung|gerecht)|\bbetreutes wohnen", re.IGNORECASE),
    "first_occupancy": re.compile(r"\berstbezug\b|\bfirst occupancy\b", re.IGNORECASE),
}
NEGATED_FURNISHED = re.compile(r"\b(un|nicht\s|nicht-)möbliert|\bunfurnished\b", re.IGNORECASE)
YEAR = re.compile(
    r"\b(?:baujahr|bj\.?|erbaut|built in|errichtet)\s*:?\s*(?:ca\.?\s*)?(1[89]\d\d|20[0-2]\d)\b",
    re.IGNORECASE,
)
ALTBAU = re.compile(r"\baltbau|\bgründerzeit|\bjahrhundertwende", re.IGNORECASE)
NEUBAU = re.compile(r"\bneubau(?!gleich)|\bnew build\b", re.IGNORECASE)
ALTBAU_MAX_YEAR = 1949

# Orientierungshilfe features that are reliably named in texts (positive mentions only).
MIETSPIEGEL_PATTERNS: dict[str, re.Pattern[str]] = {
    "whg_stuck": re.compile(r"\bstuck", re.IGNORECASE),
    "whg_hochwertiger_boden": re.compile(
        r"\b(echtholz)?parkett|\bnaturstein|\bkunststein", re.IGNORECASE
    ),
    "whg_fussbodenheizung": re.compile(r"\bfußbodenheizung|\bfussbodenheizung", re.IGNORECASE),
    "whg_einbruchsicherung_tuer": re.compile(
        r"\bsicherheitstür|\bmehrfachverriegelung", re.IGNORECASE
    ),
    "whg_verschattung": re.compile(
        r"\b(außen)?jalousien|\brollläden|\brollladen|\braffstore", re.IGNORECASE
    ),
    "whg_abstellraum": re.compile(
        r"\babstellraum|\babstellkammer|\bbesenkammer|\beinbauschrank", re.IGNORECASE
    ),
    "kue_einbaukueche": re.compile(r"\beinbauküche|\bebk\b|\bfitted kitchen", re.IGNORECASE),
    "kue_geraete": re.compile(
        r"\bgeschirrspül|\bspülmaschine|\bkühlschrank|\bdishwasher", re.IGNORECASE
    ),
    "kue_dunstabzug": re.compile(r"\bdunstabzug|\babzugshaube", re.IGNORECASE),
    "bad_separate_dusche": re.compile(
        r"\bwanne und (separate )?dusche|\bbadewanne und dusche|\bdusche und (bade)?wanne",
        re.IGNORECASE,
    ),
    "bad_bodengleiche_dusche": re.compile(
        r"\bbodengleiche dusche|\bebenerdige dusche|\bwalk-in", re.IGNORECASE
    ),
    "bad_zweites_wc": re.compile(r"\bgäste-?wc|\bzweites (bad|wc)|\bseparates wc", re.IGNORECASE),
    "bad_handtuchwaermer": re.compile(r"\bhandtuch(heizkörper|wärmer|trockner)", re.IGNORECASE),
    "geb_videosprechanlage": re.compile(r"\bvideo-?(gegen)?sprechanlage", re.IGNORECASE),
    "geb_fahrradraum": re.compile(r"\bfahrrad(keller|raum|abstell)", re.IGNORECASE),
    "umf_ruhig": re.compile(
        r"\bruhige(n)? (lage|seitenstraße|wohnstraße)|\bverkehrsberuhigt", re.IGNORECASE
    ),
    "umf_garten": re.compile(
        r"\b(eigener|privater) garten|\bmietergarten|\bgartenanteil", re.IGNORECASE
    ),
    "whg_kein_balkon": re.compile(r"\bkein(en)? balkon|\bohne balkon", re.IGNORECASE),
    "whg_einfachverglasung": re.compile(r"\beinfachverglas", re.IGNORECASE),
    "geb_seitenfluegel": re.compile(r"\bseitenflügel|\bquergebäude|\bhinterhaus", re.IGNORECASE),
    "umf_laerm": re.compile(r"\bhauptverkehrsstraße|\bstark befahren", re.IGNORECASE),
}


class RegexExtractor(FeatureExtractor):
    """Keyword rules. High precision on explicit mentions; never infers absence."""

    name = "regex"

    def extract(self, title: str | None, description: str | None) -> TextFeatures:
        """Apply all rules to the concatenated title and description."""
        text = f"{title or ''}\n{description or ''}"
        flags = {key: True for key, pattern in FLAGS.items() if pattern.search(text)}
        if (
            flags.get("furnished")
            and NEGATED_FURNISHED.search(text)
            and not re.search(r"(?<!un)(?<!nicht )(?<!nicht-)möbliert", text, re.IGNORECASE)
        ):
            flags.pop("furnished")
        year = YEAR.search(text)
        year_built = int(year.group(1)) if year else None
        year_max = ALTBAU_MAX_YEAR if ALTBAU.search(text) and not year_built else None
        year_min = 2015 if NEUBAU.search(text) and flags.get("first_occupancy") else None
        mietspiegel = {fid: True for fid, p in MIETSPIEGEL_PATTERNS.items() if p.search(text)}
        return TextFeatures(
            **flags,
            year_built=year_built,
            year_min=year_min,
            year_max=year_max,
            mietspiegel=mietspiegel,
        )
