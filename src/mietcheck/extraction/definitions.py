"""Precise field definitions shared by the extractor prompt and the silver labeller.

Wording follows the Orientierungshilfe 2026 (brochure section 11) and adds the pitfalls found
when reviewing model answers (docs/extraction_eval.md): e.g. "Neubau" is not "Erstbezug",
"Laminat" is not a high-quality floor, a kitchen is not a fitted kitchen.

``EVAL_FIELDS`` are the fields evaluated against labels: every feature that at least 2 % of
3,155 listings mention positively (extraction run of 2026-10-17), plus ``wg_room`` and
``whg_kein_balkon`` from the first label set. Rarer features cannot be evaluated on a
300-listing sample.
"""

from __future__ import annotations

DEFINITIONS: dict[str, str] = {
    # scope
    "furnished": "Wohnung wird möbliert oder teilmöbliert vermietet (Möbel inklusive). "
    "Eine Einbauküche allein ist KEINE Möblierung.",
    "temporary": "Mietvertrag ausdrücklich befristet / mit festem Enddatum, Zwischenmiete, "
    "Untermiete auf Zeit oder 'Wohnen auf Zeit'. KEINE Befristung: 'verfügbar ab', "
    "Mindestmietdauer, Kündigungsverzicht, 'Nachmieter gesucht'.",
    "swap": "Wohnungstausch-Angebot: Inserent sucht im Gegenzug eine andere Wohnung.",
    "wg_room": "Es wird nur ein einzelnes Zimmer in einer Wohngemeinschaft vermietet. "
    "'WG-geeignet' bedeutet NICHT WG-Zimmer.",
    "wbs_required": "Wohnberechtigungsschein (WBS) wird ausdrücklich verlangt.",
    "senior_housing": "Seniorenwohnung, Wohnen ab einem Mindestalter oder betreutes Wohnen.",
    "first_occupancy": "Ausdrücklich 'Erstbezug' (auch 'Erstbezug nach Sanierung'). "
    "'Neubau' allein ist KEIN Erstbezug.",
    "comprehensive_modernisation": "Ausdrücklich umfassend modernisiert / kernsaniert / "
    "vollsaniert (Wohnung oder Gebäude grundlegend erneuert). Einzelne Renovierungen "
    "(Malerarbeiten, neuer Boden, neues Bad), 'vollständig renoviert', 'frisch saniert' ohne "
    "Umfang und 'Neubau' zählen NICHT.",
    # Bad/WC
    "bad_dielenboden": "Holzdielen als Fußboden IM BAD (nicht in Wohnräumen).",
    "bad_hochwertig": "Bad ausdrücklich hochwertig ausgestattet (z. B. hochwertige "
    "Sanitärobjekte, Designbad, Eckwanne, Regendusche, Echtglas-Duschwand). "
    "'Modernes Bad' oder 'Tageslichtbad' allein reicht NICHT.",
    "bad_zweites_wc": "Zweites WC, Gäste-WC oder Bad und WC in getrennten Räumen; "
    "auch zwei Badezimmer.",
    "bad_gross": "Ein Bad mit mehr als 8 m² Grundfläche (Größe genannt oder 'großes Bad' mit "
    "Flächenangabe). 'Geräumiges Bad' ohne Fläche: null.",
    "bad_fussbodenheizung": "Fußbodenheizung im Bad (auch: Fußbodenheizung in allen Räumen / "
    "in der gesamten Wohnung). 'Fußbodenheizung' ohne Angabe der Räume: null.",
    "bad_wand_boden_hochwertig": "Bad mit ausdrücklich hochwertigen Wand- und Bodenbelägen "
    "(z. B. Feinsteinzeug, Naturstein, Marmor, großformatige Fliesen). Allgemein 'hochwertige "
    "Sanitärausstattung' zählt NICHT.",
    "bad_wandhaengendes_wc": "Wandhängendes WC (Unterputzspülkasten) oder ausdrücklich "
    "hochwertiges WC.",
    "bad_handtuchwaermer": "Handtuchheizkörper / Handtuchwärmer im Bad.",
    "bad_separate_dusche": "Badewanne UND zusätzlich eine separate Dusche (beides genannt). "
    "Nur Dusche oder nur Wanne: null.",
    "bad_bodengleiche_dusche": "Bodengleiche / ebenerdige Dusche.",
    # Küche
    "kue_hochwertiger_boden": "Hochwertiger Boden IN DER KÜCHE (Fliesen, Parkett, Naturstein, "
    "hochwertiges Linoleum). Laminat/Vinyl zählt NICHT.",
    "kue_einbaukueche": "Einbauküche / EBK vom Vermieter mitvermietet: eingebaute oder voll "
    "ausgestattete Küche mit Schränken, Herd, Spüle (auch Pantryküche/Kitchenette mit Geräten). "
    "'Große/offene/separate Küche' ohne Ausstattung ist KEINE Einbauküche. Küche des Vormieters "
    "gegen Ablöse/Abstand zählt NICHT.",
    "kue_ceran_induktion": "Ceran- oder Induktionskochfeld.",
    "kue_dunstabzug": "Dunstabzugshaube.",
    "kue_geraete": "Mitvermietete Geräte: Kühlschrank, Gefrierschrank oder Geschirrspüler.",
    # Wohnung
    "whg_kein_balkon": "Text sagt ausdrücklich, dass es KEINEN Balkon / Terrasse / Loggia gibt.",
    "whg_abstellraum": "Abstellraum / Abstellkammer in der Wohnung oder Einbauschrank. "
    "Kellerabteil zählt NICHT (das ist außerhalb der Wohnung).",
    "whg_grosser_balkon": "Großer Balkon / Terrasse / Loggia / Dachterrasse (mind. 4 m² oder "
    "ausdrücklich groß/geräumig). Ein Balkon ohne Größenhinweis: null.",
    "whg_fussbodenheizung": "Fußbodenheizung in der Wohnung (überwiegend / in den Wohnräumen). "
    "Deckenheizung zählt NICHT.",
    "whg_stuck": "Stuck, Deckenrosetten, Täfelung oder vergleichbare aufwändige Decken- und "
    "Wandverkleidung.",
    "whg_verschattung": "Außen angebrachte Rollläden, Jalousien, Raffstores oder Markisen an "
    "den Fenstern.",
    "whg_grosser_wohnraum": "Ein einzelner Wohnraum größer als 40 m² (Fläche genannt).",
    "whg_barrierearm": "Wohnung ausdrücklich barrierefrei / barrierearm / schwellenlos.",
    "whg_hochwertiger_boden": "Parkett, Echtholzdielen in gutem Zustand, Naturstein oder "
    "hochwertige Fliesen in den Wohnräumen. Laminat, Vinyl, PVC, Teppich zählen NICHT.",
    "whg_waermeschutzfenster": "Fenster ausdrücklich als Wärmeschutz-, Schallschutz-, Isolier-, "
    "Doppel- oder Dreifachverglasung beschrieben. Große, bodentiefe oder helle Fenster zählen "
    "NICHT.",
    "whg_einbruchsicherung_tuer": "Sicherheitstür / einbruchhemmende Wohnungstür / "
    "Mehrfachverriegelung.",
    # Gebäude
    "geb_fahrradraum": "Fahrradkeller, Fahrradraum oder Fahrradstellplätze auf dem Grundstück.",
    "geb_zusatzraeume": "Gemeinschaftsräume im Haus: Waschküche, Trockenraum, Gemeinschafts- "
    "oder Gästeraum, Dachgarten für Bewohner.",
    "geb_repraesentativer_eingang": "Repräsentatives oder hochwertig saniertes Treppenhaus / "
    "Eingangsbereich (z. B. Marmor, Stuck im Treppenhaus).",
    "geb_gute_instandhaltung": "Gebäude ausdrücklich in sehr gutem Zustand / frisch saniert "
    "(Fassade, Dach).",
    "geb_videosprechanlage": "Gegensprechanlage MIT Video.",
    "geb_aufzug_unter_5og": "Personenaufzug im Haus.",
    "geb_schwellenarm": "Stufenloser / schwellenarmer Zugang zum Gebäude und zur Wohnung.",
    "geb_waermedaemmung_zusaetzlich": "Nachträgliche Wärmedämmung der Fassade oder neue, "
    "moderne Heizungsanlage (z. B. Wärmepumpe).",
    # Wohnumfeld
    "umf_ruhig": "Ausdrücklich ruhige Lage (z. B. ruhige Seitenstraße, verkehrsberuhigt, am "
    "Park). 'Zentrale Lage' oder 'gute Anbindung' ist NICHT ruhig.",
    "umf_gestaltet": "Gestaltete Außenanlage auf dem Grundstück: begrünter Innenhof, "
    "Spielplatz, Sitzbereiche.",
    "umf_parkplatz": "Stellplatz, Tiefgarage oder Garage vom Vermieter angeboten "
    "(auch gegen Aufpreis).",
    "umf_garten": "Eigener Garten / Mietergarten / Gartenanteil zur alleinigen Nutzung. "
    "Gemeinschaftsgarten oder Innenhof zählt NICHT.",
}

EVAL_FIELDS: tuple[str, ...] = tuple(DEFINITIONS)
