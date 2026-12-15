// Number formatting and value display for explorer columns.
import type { Column } from "./types";

const en = (digits: number) =>
  new Intl.NumberFormat("en-GB", {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
    signDisplay: "negative", // no "-0"
  });

export const eur = (value: number | null | undefined, digits = 0) =>
  value === null || value === undefined ? "–" : `€${en(digits).format(value)}`;

export const eurM2 = (value: number | null | undefined) =>
  value === null || value === undefined ? "–" : `${eur(value, 2)}/m²`;

export const num = (value: number | null | undefined, digits = 0) =>
  value === null || value === undefined ? "–" : en(digits).format(value);

export const pct = (value: number | null | undefined, digits = 0) =>
  value === null || value === undefined ? "–" : `${en(digits).format(value * 100)}%`;

export const date = (value: string | null | undefined) =>
  value ? new Date(value).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" }) : "–";

export function formatCell(
  column: Column,
  value: string | number | boolean | null | undefined,
  labels: Record<string, Record<string, string>>,
): string {
  if (value === null || value === undefined || value === "") return "–";
  const mapped = labels[column.key]?.[String(value)];
  if (mapped) return mapped;
  switch (column.kind) {
    case "bool":
      return value ? "yes" : "no";
    case "money":
      return eur(Number(value), column.digits);
    case "percent":
      return pct(Number(value));
    case "number": {
      const text = num(Number(value), column.digits);
      if (column.unit.startsWith("€")) return `€${text}${column.unit.slice(1)}`;
      return column.unit ? `${text} ${column.unit}` : text;
    }
    case "date":
      return date(String(value));
    default:
      return String(value);
  }
}
