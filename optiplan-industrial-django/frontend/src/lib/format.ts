const numberFormat = new Intl.NumberFormat("pt-BR", { maximumFractionDigits: 2 });
const dateTimeFormat = new Intl.DateTimeFormat("pt-BR", { dateStyle: "short", timeStyle: "short" });
const dateFormat = new Intl.DateTimeFormat("pt-BR", { dateStyle: "short", timeZone: "UTC" });

export const EMPTY = "—";

/** Formata números ou decimais vindos como string da API. Valor ausente ou inválido vira "—". */
export function formatNumber(value: string | number | null | undefined): string {
  if (value === null || value === undefined || value === "") return EMPTY;
  const parsed = typeof value === "number" ? value : Number(value);
  return Number.isFinite(parsed) ? numberFormat.format(parsed) : EMPTY;
}

/** OEE guardado de 0 a 1 é exibido como porcentagem. */
export function formatPercent(fraction: string | number | null | undefined): string {
  if (fraction === null || fraction === undefined || fraction === "") return EMPTY;
  const parsed = typeof fraction === "number" ? fraction : Number(fraction);
  return Number.isFinite(parsed) ? `${numberFormat.format(parsed * 100)}%` : EMPTY;
}

export function formatDateTime(iso: string | null | undefined): string {
  if (!iso) return EMPTY;
  const date = new Date(iso);
  return Number.isNaN(date.getTime()) ? EMPTY : dateTimeFormat.format(date);
}

/** Datas "AAAA-MM-DD" sem deslocamento de fuso. */
export function formatDate(isoDate: string | null | undefined): string {
  if (!isoDate) return EMPTY;
  const date = new Date(`${isoDate}T00:00:00Z`);
  return Number.isNaN(date.getTime()) ? EMPTY : dateFormat.format(date);
}
