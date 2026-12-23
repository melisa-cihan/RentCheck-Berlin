import type { CheckRequest } from "./types";

/** Example flat that fills the rent check until the user enters their own. */
export const DEFAULTS: CheckRequest = {
  street: "Holzmannstraße",
  number: "10",
  plz: "12099",
  area_m2: 60,
  year_built: 1910,
  rent_cold: 950,
  energy_kwh: null,
  full_equipment: true,
  features: {},
  others_absent: false,
};

const KEY = "mietcheck-draft";

// Storage can be blocked by the browser; the check then starts with the example.
export function saveDraft(form: CheckRequest | null) {
  try {
    if (form) sessionStorage.setItem(KEY, JSON.stringify(form));
    else sessionStorage.removeItem(KEY);
  } catch {}
}

export function loadDraft(): CheckRequest | null {
  try {
    const saved = sessionStorage.getItem(KEY);
    return saved ? { ...DEFAULTS, ...JSON.parse(saved) } : null;
  } catch {
    return null;
  }
}
