// Response types of the FastAPI backend (src/mietcheck/api/app.py).

export type Status = "likely_over" | "uncertain" | "likely_compliant";
export type Category = "regular" | "furnished" | "temporary" | "furnished_temporary";
export type ColumnKind =
  | "text" | "number" | "money" | "percent" | "bool" | "date" | "link" | "status";

export interface Column {
  key: string;
  label: string;
  kind: ColumnKind;
  digits: number;
  unit: string;
}

export interface Option {
  key: string;
  label: string;
  short?: string;
}

export interface Meta {
  status: Option[];
  categories: Option[];
  portals: Option[];
  bezirke: string[];
  pinned: Column[];
  groups: Record<string, Column[]>;
  value_labels: Record<string, Record<string, string>>;
  data_source: string;
}

export interface Summary {
  listings: number;
  flats: number;
  assessed_regular: number;
  share_over: number;
  median_excess: number | null;
  median_ratio: number | null;
  /** Rent / comparative rent of the regular flats per status: the middle of each of 100 equal parts. */
  ratio_quantiles: Record<Status, number[]>;
  days: number;
  last_update: string;
  categories: {
    key: Category;
    label: string;
    n: Record<Status, number>;
    share: Record<Status, number>;
  }[];
  per_day: { date: string; n: number }[];
  geo_precision: Record<string, number>;
  excluded: Record<string, number>;
  collection: {
    start: string | null;
    end: string | null;
    coverage: number | null;
    gap_threshold_minutes: number;
    gaps: { portal: string; start: string; end: string; hours: number }[];
  } | null;
}

export type Row = Record<string, string | number | boolean | null> & {
  portal: string;
  listing_id: string;
  prob_class: Status;
};

export interface ListingPage {
  total: number;
  page: number;
  size: number;
  status_counts: Record<Status, number>;
  rows: Row[];
}

export interface ListingDetail {
  listing: Row;
  features: { id: string; group: string; text: string; sign: "plus" | "minus"; present: boolean }[];
  duplicates: {
    portal: string;
    listing_id: string;
    url: string;
    rent_cold: number | null;
    first_seen: string;
    last_seen: string;
  }[];
}

export interface GroupStat {
  key: string;
  label: string;
  n: number;
  share: number | null;
  ratio: number | null;
}

export interface Insights {
  min_group: number;
  category: GroupStat[];
  portal: GroupStat[];
  landlord: GroupStat[];
  size: GroupStat[];
  bezirk: GroupStat[];
  histogram: { edges: number[]; counts: Record<string, number[]> };
}

export interface AreaProps {
  id: string;
  name: string;
  n: number;
  share: number | null;
  ratio: number | null;
}

export interface MapData {
  min_flats: number;
  geojson: GeoJSON.FeatureCollection<GeoJSON.Geometry, AreaProps>;
}

export interface FeatureGroup {
  id: string;
  name: string;
  minus: { id: string; text: string }[];
  plus: { id: string; text: string }[];
}

export interface CheckRequest {
  street: string;
  number: string;
  plz: string;
  area_m2: number;
  year_built: number;
  rent_cold: number;
  energy_kwh: number | null;
  full_equipment: boolean;
  features: Record<string, boolean>;
  others_absent: boolean;
}

export interface Interval {
  low: number;
  high: number;
}

export interface CheckResult {
  geo: {
    precision: string;
    wohnlagen: string[];
    regions: string[];
    bezirk: string | null;
    ortsteil: string | null;
  };
  in_scope: boolean;
  reasons_out_of_scope: string[];
  exempt_new_build: boolean | null;
  cells: { wohnlage: string; row: number; period: string; lower: number; mean: number; upper: number }[];
  ovm: Interval | null;
  cap: Interval | null;
  verdict: "definitely_over" | "definitely_compliant" | "possibly_over" | "not_assessable" | "exempt_new_build" | "possibly_exempt";
  p_over_cap: number | null;
  ovm_p10: number | null;
  ovm_p50: number | null;
  ovm_p90: number | null;
  excess_min: number | null;
  rent_per_m2: number;
}

export interface ModelReport {
  n: number;
  target: string;
  cv: { cv: string; model: string; r2: number; mae: number; n: number }[];
  importance: { feature: string; label: string; mean_abs_shap: number }[];
  effects: { feature: string; label: string; groups: { group: string; mean_shap: number; n: number }[] }[];
}

export interface RentHistory {
  source: string;
  base_year: string;
  current_year: string;
  yearly: { year: string; n: number; p25: number; median: number; p75: number }[];
  bezirke: { bezirk: string; then: number; now: number; n_then: number; n_now: number; change: number }[];
}

export interface SurvivalGroup {
  key: string;
  label: string;
  n: number;
  offline: number;
  median_days: number | null;
  curve: { day: number; survival: number }[];
}

export interface TimeOnMarket {
  snapshot: string;
  offline_after_hours: number;
  min_events: number;
  n: number;
  offline: number;
  by_class: SurvivalGroup[];
  by_category: SurvivalGroup[];
}

interface ChangeSummary {
  n: number;
  median_change: number | null;
  median_old: number | null;
  median_new: number | null;
}

export interface MietspiegelChange {
  editions: [number, number];
  overall: ChangeSummary;
  by_wohnlage: Record<string, ChangeSummary>;
  by_period: Record<string, ChangeSummary>;
}
