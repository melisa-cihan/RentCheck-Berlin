"use client";
// MapLibre choropleth: areas coloured on one red ramp, grey where too few flats; hover tooltip.
import type { GeoJSONSource, MapLayerMouseEvent } from "maplibre-gl";
import maplibregl from "maplibre-gl/dist/maplibre-gl-csp";
import { useTheme } from "next-themes";
import { useEffect, useRef, useState } from "react";
import { num, pct } from "@/lib/format";
import { type Measure, NO_DATA, rampColor } from "@/lib/palette";
import type { AreaProps, MapData } from "@/lib/types";


// No external basemap: the boundaries are the map (works offline, no API key, no tracking).
maplibregl.setWorkerUrl("/maplibre-gl-csp-worker.js");

const ATTRIBUTION =
  "Districts: Geoportal Berlin (dl-de/zero-2-0) · LOR: Amt für Statistik Berlin-Brandenburg (CC BY 3.0 DE)";
const BERLIN: [number, number, number, number] = [13.088, 52.338, 13.761, 52.675];

/** Design token as a colour MapLibre understands (it cannot read CSS variables). */
const tokenColor = (name: string) =>
  `rgb(${getComputedStyle(document.documentElement).getPropertyValue(`--${name}`).trim().split(/\s+/).join(",")})`;

/** Changes whenever the theme class or the colour set on <html> changes. */
function useLook(): string {
  const [look, setLook] = useState("");
  useEffect(() => {
    const root = document.documentElement;
    const read = () => setLook(`${root.className} ${root.dataset.palette ?? ""}`);
    read();
    const observer = new MutationObserver(read);
    observer.observe(root, { attributes: true, attributeFilter: ["class", "data-palette"] });
    return () => observer.disconnect();
  }, []);
  return look;
}

function colour(data: MapData, measure: Measure, [lo, hi]: [number, number], dark: boolean): MapData["geojson"] {
  return {
    ...data.geojson,
    features: data.geojson.features.map((f) => {
      const value = f.properties[measure];
      return { ...f, properties: { ...f.properties, fill: value === null ? NO_DATA : rampColor(value, lo, hi, dark) } };
    }),
  };
}

function tooltip(p: AreaProps, minFlats: number): string {
  if (p.share === null) return `<strong>${p.name}</strong><br/>not enough data (${p.n} of at least ${minFlats} flats)`;
  return `<strong>${p.name}</strong><br/>${pct(p.share)} likely over the limit<br/>Median ${num(p.ratio, 2)}× comparative rent · ${num(p.n)} flats`;
}

export default function ChoroplethMap({ data, measure, range, selected, onSelect }: {
  data: MapData;
  measure: Measure;
  range: [number, number];
  selected: string | null;
  onSelect: (id: string | null) => void;
}) {
  const container = useRef<HTMLDivElement>(null);
  const map = useRef<maplibregl.Map | null>(null);
  const { resolvedTheme } = useTheme();
  const theme = resolvedTheme === "dark" ? "dark" : "light";
  const look = useLook();
  const latest = useRef({ data, measure, range, onSelect });
  latest.current = { data, measure, range, onSelect };

  useEffect(() => {
    if (!container.current) return;
    const m = new maplibregl.Map({
      container: container.current,
      style: {
        version: 8,
        sources: {},
        layers: [], // transparent: the glow behind the map is CSS (.map-glow)
      },
      attributionControl: { compact: true, customAttribution: ATTRIBUTION },
      bounds: BERLIN,
      fitBoundsOptions: { padding: 28 },
      minZoom: 8,
      maxZoom: 15,
    });
    m.addControl(new maplibregl.NavigationControl({ showCompass: false }), "top-right");
    const popup = new maplibregl.Popup({ closeButton: false, closeOnClick: false, offset: 12 });
    m.on("load", () => {
      const { data: d, measure: ms, range: r } = latest.current;
      m.addSource("areas", { type: "geojson", data: colour(d, ms, r, theme === "dark"), promoteId: "id" });
      m.addLayer({ id: "fill", type: "fill", source: "areas", paint: { "fill-color": ["get", "fill"], "fill-opacity": ["case", ["boolean", ["feature-state", "hover"], false], 0.78, 1] } });
      m.addLayer({ id: "line", type: "line", source: "areas", paint: { "line-color": tokenColor("bg"), "line-width": 1.5 } });
      m.addLayer({
        id: "selected",
        type: "line",
        source: "areas",
        paint: { "line-color": tokenColor("ink"), "line-width": 3 },
        filter: ["==", ["get", "id"], ""],
      });
    });
    let hovered: string | undefined;
    const hover = (id: string | undefined) => {
      if (id === hovered) return;
      if (hovered) m.setFeatureState({ source: "areas", id: hovered }, { hover: false });
      if (id) m.setFeatureState({ source: "areas", id }, { hover: true });
      hovered = id;
    };
    m.on("mousemove", "fill", (e: MapLayerMouseEvent) => {
      const p = e.features?.[0]?.properties as AreaProps | undefined;
      if (!p) return;
      hover(p.id);
      m.getCanvas().style.cursor = "pointer";
      popup.setLngLat(e.lngLat).setHTML(tooltip(p, latest.current.data.min_flats)).addTo(m);
    });
    m.on("mouseleave", "fill", () => {
      hover(undefined);
      m.getCanvas().style.cursor = "";
      popup.remove();
    });
    m.on("click", (e) => {
      const hit = m.queryRenderedFeatures(e.point, { layers: ["fill"] })[0];
      latest.current.onSelect(hit ? String(hit.properties.id) : null);
    });
    map.current = m;
    if (process.env.NODE_ENV !== "production") (window as unknown as { __map: unknown }).__map = m;
    return () => {
      popup.remove();
      m.remove();
      map.current = null;
    };
  }, [theme]);

  useEffect(() => {
    const m = map.current;
    if (!m?.getLayer("line")) return;
    m.setPaintProperty("line", "line-color", tokenColor("bg"));
    m.setPaintProperty("selected", "line-color", tokenColor("ink"));
  }, [look]);

  useEffect(() => {
    const source = map.current?.getSource("areas") as GeoJSONSource | undefined;
    source?.setData(colour(data, measure, range, theme === "dark"));
  }, [data, measure, range, theme]);

  useEffect(() => {
    const m = map.current;
    if (m?.getLayer("selected")) m.setFilter("selected", ["==", ["get", "id"], selected ?? ""]);
  }, [selected]);

  return <div ref={container} className="map-glow h-[22rem] w-full sm:h-[min(78vh,720px)] overflow-hidden rounded-[1.75rem]" />;
}
