// Thin typed client for the FastAPI backend (proxied under /api by next.config.mjs).
import type {
  CheckRequest, CheckResult, FeatureGroup, Insights, ListingDetail, ListingPage, MapData, Meta,
  MietspiegelChange, ModelReport, RentHistory, Summary, TimeOnMarket,
} from "./types";

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, init);
  if (!response.ok) {
    throw new ApiError(response.status, `${response.status} ${response.statusText}: ${path}`);
  }
  const type = response.headers.get("content-type") ?? "";
  return (type.includes("json") ? response.json() : response.text()) as Promise<T>;
}

export type Params = Record<string, string | number | string[] | undefined | null>;

/** Query string with repeated keys for lists; empty values are left out. */
export function queryString(params: Params): string {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value === undefined || value === null || value === "") continue;
    for (const item of Array.isArray(value) ? value : [value]) search.append(key, String(item));
  }
  const text = search.toString();
  return text ? `?${text}` : "";
}

export const api = {
  meta: () => request<Meta>("/api/meta"),
  summary: () => request<Summary>("/api/summary"),
  listings: (params: Params) => request<ListingPage>(`/api/listings${queryString(params)}`),
  listing: (portal: string, id: string) =>
    request<ListingDetail>(`/api/listings/${encodeURIComponent(portal)}/${encodeURIComponent(id)}`),
  map: (level: string, category: string[]) =>
    request<MapData>(`/api/map/${level}${queryString({ category })}`),
  insights: () => request<Insights>("/api/insights"),
  model: () => request<ModelReport>("/api/model"),
  history: () => request<RentHistory>("/api/history"),
  timeOnMarket: () => request<TimeOnMarket>("/api/time-on-market"),
  mietspiegelChange: () => request<MietspiegelChange>("/api/mietspiegel-change"),
  features: () => request<FeatureGroup[]>("/api/features"),
  methodology: () => request<string>("/api/methodology"),
  check: (body: CheckRequest) =>
    request<CheckResult>("/api/check", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify(body),
    }),
};
