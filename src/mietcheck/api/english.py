"""English texts for the web API.

The Streamlit app, the analysis reports and the Mietspiegel definitions are German. The web front
end is English, so the API translates labels on their way out. Data (street names, listing titles)
and filter keys are never translated. Terms follow the glossary in ``docs/website_guide.md``.
"""

from __future__ import annotations

from typing import Any

TEXT = {
    # classes and categories
    "wahrscheinlich über Grenze": "likely over the limit",
    "über Grenze": "over the limit",
    "unklar": "unclear",
    "wahrscheinlich zulässig": "likely compliant",
    "zulässig": "compliant",
    "sicher über Grenze": "certainly over the limit",
    "möglicherweise über Grenze": "possibly over the limit",
    "sicher zulässig": "certainly compliant",
    "nicht bewertbar": "not assessable",
    "regulär": "regular",
    "nur möbliert": "furnished only",
    "nur befristet": "temporary only",
    "möbliert + befristet": "furnished + temporary",
    "inberlinwohnen (landeseigen)": "inberlinwohnen (state-owned)",
    "privat": "private",
    "gewerblich": "commercial",
    "landeseigen": "state-owned",
    "über Mietpreisbremse (> 110 %)": "above the rent brake limit (> 110%)",
    "Mietpreisüberhöhung (> 120 %, § 5 WiStG)": "excessive rent (> 120%, § 5 WiStG)",
    "Wucher-Schwelle (> 150 %)": "usury threshold (> 150%)",
    "Wohnungstausch": "Flat swap",
    "WBS erforderlich (Miete meist gebunden)": "WBS permit required (rent usually regulated)",
    "WG-Zimmer": "Room in a shared flat",
    "keine Nettokaltmiete": "No net cold rent",
    "keine Wohnfläche": "No floor area",
    "nicht in Berlin": "Not in Berlin",
    # explorer column groups
    "Miete": "Rent",
    "Kosten": "Costs",
    "Vergleichsmiete": "Comparative rent",
    "Bewertung": "Assessment",
    "Lage": "Location",
    "Wohnung": "Flat",
    "Ausstattung": "Equipment",
    "Inserat": "Listing",
    "Dubletten & Ausnahmen": "Duplicates & exemptions",
    # explorer columns
    "Bezirk": "District",
    "Einordnung": "Class",
    "P(über Grenze)": "P(over limit)",
    "Kaltmiete": "Cold rent",
    "Kaltmiete/m²": "Cold rent/m²",
    "Miete / Vergleichsmiete": "Rent / comparative rent",
    "Überschreitung (Median)": "Excess (median)",
    "Warmmiete": "Warm rent",
    "Nebenkosten": "Service charges",
    "Heizkosten": "Heating costs",
    "strikt min.": "strict min.",
    "strikt max.": "strict max.",
    "strikte Einordnung": "Strict class",
    "Schwere": "Severity",
    "Mietspiegelfelder": "Mietspiegel cells",
    "bekannte Merkmale": "Known features",
    "Merkmalsextraktion": "Feature extraction",
    "Straße": "Street",
    "PLZ": "Postcode",
    "Ortsteil": "Quarter",
    "Ost/West": "East/West",
    "Wohnlage": "Location class",
    "Lagegenauigkeit": "Location precision",
    "LOR-Planungsraum": "LOR planning area",
    "Fläche": "Floor area",
    "Zimmer": "Rooms",
    "Etage": "Floor",
    "Baujahr": "Year built",
    "Zustand": "Condition",
    "Heizung": "Heating",
    "Energiekennwert": "Energy use",
    "Energieklasse": "Energy class",
    "Balkon": "Balcony",
    "Einbauküche": "Fitted kitchen",
    "Aufzug": "Lift",
    "Keller": "Cellar",
    "Garten": "Garden",
    "stufenlos": "Step-free",
    "Titel": "Title",
    "Kategorie": "Category",
    "Vermieter": "Landlord",
    "zuerst gesehen": "First seen",
    "zuletzt gesehen": "Last seen",
    "Inserate dieser Wohnung": "Listings of this flat",
    "Portale": "Portals",
    "umfassend modernisiert": "Comprehensively modernised",
    "Neubau-Ausnahme": "New-build exemption",
    # values
    "Adresse": "Address",
    "Koordinaten": "Coordinates",
    "keine": "None",
    "neuwertig": "as new",
    "Erstbezug": "first occupancy",
    "Erstbezug nach Sanierung": "first occupancy after refurbishment",
    "gepflegt": "well kept",
    "renoviert": "refurbished",
    "modernisiert": "modernised",
    "vollständig renoviert": "fully renovated",
    "renovierungsbedürftig": "in need of renovation",
    "nach Vereinbarung": "negotiable",
    "Zentralheizung": "central heating",
    "Etagenheizung": "underfloor heating",  # portal value "floor_heating"
    "Fernwärme": "district heating",
    "Wärmepumpe": "heat pump",
    "Gasheizung": "gas heating",
    "Etagen-Zentralheizung": "self-contained central heating",
    "Blockheizkraftwerk": "combined heat and power",
    "Ölheizung": "oil heating",
    "Elektroheizung": "electric heating",
    "Nachtspeicher": "night storage heater",
    "Pelletheizung": "wood pellet heating",
    "LLM + Regeln": "LLM + rules",
    "nur Regeln": "rules only",
    # model report
    "Wohnfläche (m²)": "Floor area (m²)",
    "Energiekennwert (kWh/m²a)": "Energy use (kWh/m²a)",
    "Ost (alte Bezirksgrenzen)": "East Berlin (former border)",
    "Entfernung zum Alexanderplatz (km)": "Distance to Alexanderplatz (km)",
    "Breitengrad": "Latitude",
    "Längengrad": "Longitude",
    "Vermietertyp": "Landlord type",
    "Mittelwert": "Mean",
    "räumlich (Bezirk)": "spatial (district)",
    "zufällig": "random",
    "Angebotsmiete / ortsübliche Vergleichsmiete (Median-Schätzung)": (
        "Asking rent / local comparative rent (median estimate)"
    ),
    "unbekannt": "unknown",
    "ja": "yes",
    "nein": "no",
    # Orientierungshilfe groups
    "Bad/WC/Gäste-WC": "Bathroom/WC",
    "Küche": "Kitchen",
    "Gebäude": "Building",
    "Wohnumfeld": "Surroundings",
}

# Location class and former East/West are plain data values; the front end shows these labels.
DATA_LABELS = {
    "wohnlage": {"einfach": "simple", "mittel": "medium", "gut": "good"},
    "region": {"Ost": "East", "West": "West"},
}

# Orientierungshilfe features by id.
FEATURE_TEXT = {
    "bad_kein_hwb": "No washbasin or only a small one (≤ 50 cm)",
    "bad_wc_ohne_lueftung": "WC without any ventilation",
    "bad_dielenboden": "Floorboards in the bathroom (not suitable for wet rooms)",
    "bad_nicht_beheizbar": "Bathroom without heating, or with wood/coal or electric radiant heater",
    "bad_kein_warmwasser": "No adequate hot water supply",
    "bad_freistehende_wanne": (
        "Freestanding bathtub without separate shower in an unmodernised bathroom"
    ),
    "bad_nicht_gefliest": "Walls in the splash area not adequately tiled or protected",
    "bad_ohne_fenster": "Bathroom with WC but no window",
    "bad_keine_dusche": "No way to take a shower",
    "bad_klein": "Small bathroom (< 4 m²)",
    "bad_grosses_waschbecken": "Very large, double or two washbasins",
    "bad_hochwertig": "Exceptional, high-quality fittings",
    "bad_innen_entlueftung": "Internal bathroom with modern, controlled ventilation",
    "bad_zweites_wc": "Second WC in the flat, or bathroom and WC separate",
    "bad_gross": "At least one bathroom > 8 m²",
    "bad_fussbodenheizung": "Underfloor heating in the bathroom",
    "bad_wand_boden_hochwertig": "High-quality wall and floor covering",
    "bad_wandhaengendes_wc": (
        "Wall-hung WC with concealed cistern, or high-quality floor-standing WC"
    ),
    "bad_handtuchwaermer": "Heated towel rail",
    "bad_separate_dusche": "Additional shower separate from the bathtub",
    "bad_bodengleiche_dusche": "Walk-in shower at floor level",
    "kue_ohne_fenster": "Kitchen without window and without adequate ventilation",
    "kue_keine_kochmoeglichkeit": "No cooking facilities, or cooker without oven",
    "kue_keine_spuele": "No sink",
    "kue_kein_warmwasser": "No adequate hot water supply",
    "kue_nicht_beheizbar": "Kitchen without heating, or with wood/coal heating",
    "kue_kein_geschirrspueler_anschluss": "No space or connection for a dishwasher",
    "kue_keine_wandfliesen": "No wall tiles or wall protection at the worktop",
    "kue_hochwertiger_boden": "High-quality flooring in good condition",
    "kue_gross": "Separate kitchen ≥ 14 m²",
    "kue_einbaukueche": "Fitted kitchen with wall and base units, cooker and sink",
    "kue_ceran_induktion": "Ceramic or induction hob",
    "kue_dunstabzug": "Extractor hood",
    "kue_geraete": "Fridge, freezer or dishwasher",
    "kue_kuechenblock": "Freestanding kitchen island",
    "whg_einfachverglasung": "Mostly single glazing",
    "whg_elektro_unzureichend": "Inadequate electrical installation",
    "whg_elektro_aufputz": "Electrical wiring mostly surface-mounted",
    "whg_sanitaer_aufputz": "Plumbing mostly surface-mounted",
    "whg_keine_waschmaschine": (
        "No space or connection for a washing machine in bathroom or kitchen"
    ),
    "whg_schlechter_schnitt": "Poor layout (room only reachable through another room)",
    "whg_kein_balkon": "No balcony, terrace, loggia or winter garden (where structurally possible)",
    "whg_eg_ohne_einbruchschutz": "Ground floor without burglary or privacy protection",
    "whg_abstellraum": "Storage room in the flat (≥ 1 m²) or built-in wardrobe",
    "whg_grosser_balkon": "Large balcony, terrace, loggia or winter garden (≥ 4 m²)",
    "whg_fussbodenheizung": "Mostly underfloor heating",
    "whg_stuck": "Elaborate ceiling or wall finish (stucco, panelling)",
    "whg_heizungsrohre_unterputz": "Heating pipes mostly concealed",
    "whg_verschattung": "External shading (e.g. roller shutters)",
    "whg_grosser_wohnraum": "One living room > 40 m²",
    "whg_barrierearm": "Low-barrier flat design",
    "whg_hochwertiger_boden": ("High-quality parquet, natural stone or tiles in most living rooms"),
    "whg_waermeschutzfenster": "Thermal or sound insulation windows (installed since 2002)",
    "whg_einbruchsicherung_tuer": "Additional burglary protection on the flat door",
    "geb_treppenhaus_schlecht": "Staircase or entrance mostly in poor condition",
    "geb_kein_keller": "No storage space outside the flat (e.g. cellar)",
    "geb_frei_zugaenglich": "Building entrance or staircase freely accessible at all times",
    "geb_schlechte_instandhaltung": "Poor state of repair",
    "geb_seitenfluegel": "Side wing or rear building in a densely built block",
    "geb_ohne_aufzug_ab_5og": "Fifth floor or higher without a lift",
    "geb_keine_gegensprechanlage": "No intercom with electric door opener",
    "geb_waermedaemmung_unzureichend": (
        "Inadequate thermal insulation or heating system from before 1995"
    ),
    "geb_fahrradraum": "Lockable bicycle room or spaces on the property",
    "geb_zusatzraeume": "Shared rooms (guest flat, drying room ...)",
    "geb_repraesentativer_eingang": (
        "Prestigious or high-quality refurbished entrance and staircase"
    ),
    "geb_gute_instandhaltung": "Above-average state of repair",
    "geb_videosprechanlage": "Video intercom",
    "geb_aufzug_unter_5og": "Lift in a building with fewer than five upper floors",
    "geb_schwellenarm": "Low-threshold access to building and flat",
    "geb_waermedaemmung_zusaetzlich": (
        "Additional thermal insulation or modern heating system from 2009 or later"
    ),
    "geb_energie_gt_145": "Energy use > 145 kWh/(m²a)",
    "geb_energie_gt_195": "Energy use > 195 kWh/(m²a)",
    "geb_energie_gt_235": "Energy use > 235 kWh/(m²a)",
    "geb_energie_lt_120": "Energy use < 120 kWh/(m²a)",
    "geb_energie_lt_100": "Energy use < 100 kWh/(m²a)",
    "geb_energie_lt_80": "Energy use < 80 kWh/(m²a)",
    "umf_laerm": "Location with particularly high noise",
    "umf_geruch": "Location with particularly strong odours",
    "umf_keine_fahrradabstellmoeglichkeit": "No bicycle parking on the property",
    "umf_ruhig": "Particularly quiet location",
    "umf_gestaltet": "Elaborately landscaped grounds on the property",
    "umf_parkplatz": "Car parking space nearby provided by the landlord",
    "umf_garten": "Garden for exclusive use or tenant garden",
}


def english(value: Any) -> Any:
    """``value`` with every known German label replaced, in nested dicts (also keys) and lists."""
    if isinstance(value, str):
        return TEXT.get(value, value)
    if isinstance(value, dict):
        return {english(k): english(v) for k, v in value.items()}
    if isinstance(value, list):
        return [english(v) for v in value]
    return value
