// German number formatting and value display for explorer columns.
import type { Column } from "./types";

const de = (digits: number) =>
  new Intl.NumberFormat("de-DE", {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
    signDisplay: "negative", // no "-0"
  });

export const eur = (value: number | null | undefined, digits = 0) =>
  value === null || value === undefined ? "–" : `${de(digits).format(value)} €`;

export const num = (value: number | null | undefined, digits = 0) =>
  value === null || value === undefined ? "–" : de(digits).format(value);

export const pct = (value: number | null | undefined, digits = 0) =>
  value === null || value === undefined ? "–" : `${de(digits).format(value * 100)} %`;

export const date = (value: string | null | undefined) =>
  value ? new Date(value).toLocaleDateString("de-DE") : "–";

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
      return value ? "ja" : "nein";
    case "money":
      return eur(Number(value), column.digits);
    case "percent":
      return pct(Number(value));
    case "number": {
      const text = num(Number(value), column.digits);
      return column.unit ? `${text} ${column.unit}` : text;
    }
    case "date":
      return date(String(value));
    default:
      return String(value);
  }
}
