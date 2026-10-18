"""'Check my rent': legal maximum for a flat entered by the user."""

from __future__ import annotations

import streamlit as st
from common import address_index, engine, fmt_eur, page

from mietcheck.domain.legal import legal_rent
from mietcheck.domain.models import FlatQuery
from mietcheck.domain.orientierungshilfe import EnergyInput, energy_checkboxes
from mietcheck.domain.probabilistic import probability_over_cap, simulate_ovm
from mietcheck.geo.addresses import ParsedAddress

page("Mietcheck", "🧮")
st.title("Mietcheck: Was ist die zulässige Miete?")
st.info(
    "Orientierung nach Berliner Mietspiegel 2026 und Mietpreisbremse (§ 556d BGB). "
    "Keine Rechtsberatung – im Zweifel an den Berliner Mieterverein wenden.",
    icon="ℹ️",
)

table, hilfe = engine()
with st.form("flat"):
    a1, a2, a3 = st.columns([3, 1, 1])
    street = a1.text_input("Straße", "Holzmannstraße")
    number = a2.text_input("Hausnummer", "10")
    plz = a3.text_input("PLZ", "12099")
    b1, b2, b3 = st.columns(3)
    area = b1.number_input("Wohnfläche (m²)", 10.0, 300.0, 60.0, 0.5)
    year = b2.number_input("Baujahr", 1850, 2024, 1910)
    rent = b3.number_input("Nettokaltmiete (€/Monat)", 0.0, 10_000.0, 950.0, 10.0)
    c1, c2 = st.columns(2)
    kwh = c1.number_input("Energieverbrauchskennwert kWh/(m²a) (0 = unbekannt)", 0, 500, 0)
    full = c2.checkbox("Sammelheizung, Bad und WC in der Wohnung", value=True)
    st.write("**Merkmale** (nur ankreuzen, was zutrifft; nicht angekreuzt = unbekannt)")
    chosen: dict[str, bool] = {}
    tabs = st.tabs([g.name for g in hilfe.groups.values()])
    for tab, group in zip(tabs, hilfe.groups.values(), strict=True):
        with tab:
            m, p = st.columns(2)
            m.caption("wohnwertmindernd (−)")
            p.caption("wohnwerterhöhend (+)")
            for col, feats in ((m, group.minus), (p, group.plus)):
                for f in feats:
                    if f.kind != "energy" and col.checkbox(f.text, key=f.id):
                        chosen[f.id] = True
    all_known = st.checkbox("Alle nicht angekreuzten Merkmale treffen NICHT zu (engere Spanne)")
    submitted = st.form_submit_button("Berechnen", type="primary")

if submitted:
    geo = address_index().resolve(ParsedAddress(street=street, number=number, plz=plz))
    if geo.precision == "none":
        st.warning(
            "Adresse nicht im Wohnlagenverzeichnis gefunden – alle Wohnlagen werden berücksichtigt."
        )
    features: dict[str, bool | None] = (
        {fid: False for fid in hilfe.all_feature_ids()} if all_known else {}
    )
    features.update(chosen)
    query = FlatQuery(
        area_m2=area,
        year_min=int(year),
        year_max=int(year),
        wohnlagen=geo.wohnlagen,
        regions=geo.regions,
        features=features,
        energy_kwh=kwh or None,
        full_equipment=full,
    )
    result = legal_rent(query, table, hilfe)
    if not result.in_scope:
        st.error("Nicht im Anwendungsbereich: " + "; ".join(result.reasons_out_of_scope))
        st.stop()
    if result.exempt_new_build is not False:
        st.warning(
            "Erstbezug nach dem 1.10.2014: Neubauten sind von der Mietpreisbremse "
            "ausgenommen (§ 556f BGB). Werte nur zur Orientierung."
        )
    assert result.ovm and result.cap
    st.subheader("Ergebnis")
    loc = ", ".join(sorted(w.value for w in geo.wohnlagen))
    st.write(
        f"Wohnlage: **{loc}** · Region: **{'/'.join(sorted(r.value for r in geo.regions))}** "
        f"· Zuordnung: {geo.precision} · Mietspiegelfeld(er): "
        + ", ".join(
            f"{c.wohnlage} Zeile {c.row} ({c.lower:.2f} / {c.mean:.2f} / {c.upper:.2f} €/m²)"
            for c in result.cells
        )
    )
    energy = EnergyInput(kwh=kwh or None)
    samples = simulate_ovm(
        query, table, hilfe, {}, n=2000, energy_flags=energy_checkboxes(hilfe, energy)
    )
    p_over = probability_over_cap(rent / area, samples)
    r1, r2, r3 = st.columns(3)
    r1.metric("Ortsübliche Vergleichsmiete", f"{result.ovm.low:.2f} – {result.ovm.high:.2f} €/m²")
    r2.metric(
        "Höchstzulässig (Mietpreisbremse)",
        f"{fmt_eur(result.cap.low * area)} – {fmt_eur(result.cap.high * area)}",
    )
    r3.metric("Ihre Miete", f"{rent / area:.2f} €/m²", fmt_eur(rent), delta_color="off")
    if rent > result.cap.high * area:
        st.error(
            f"🔴 Über der Grenze – auch im günstigsten Fall für den Vermieter. "
            f"Mindestens {fmt_eur(rent - result.cap.high * area)} pro Monat zu viel "
            "(sofern keine Ausnahme wie Vormiete oder umfassende Modernisierung gilt)."
        )
    elif rent <= result.cap.low * area:
        st.success("🟢 Zulässig – auch im ungünstigsten Fall für den Vermieter.")
    else:
        st.warning(
            f"🟡 Möglicherweise über der Grenze (Wahrscheinlichkeit ca. "
            f"{p_over:.0%}). Genauere Angaben zu den Merkmalen engen die Spanne ein."
        )
    st.caption(
        "Spanne: ungünstigste und günstigste Annahme für alle unbekannten Merkmale "
        "und Lagen. Die Orientierungshilfe zur Spanneneinordnung ist nicht Teil des "
        "qualifizierten Mietspiegels."
    )
