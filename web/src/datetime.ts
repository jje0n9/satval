export const pad = (value: number) => String(value).padStart(2, "0");

export function daysInMonth(year: number, month: number): number {
  const date = new Date(0);
  date.setUTCFullYear(year, month + 1, 0);
  return date.getUTCDate();
}

export function dateKey(year: number, month: number, day: number): string {
  return `${String(year).padStart(4, "0")}-${pad(month + 1)}-${pad(day)}`;
}

export function utcParts(value: unknown) {
  if (typeof value !== "string") return null;
  const match =
    /^(\d{4})-(\d{2})-(\d{2})[T ](\d{2}):(\d{2})(?::(\d{2})(\.\d+)?)?(Z|[+-]\d{2}:\d{2})$/i.exec(
      value,
    );
  if (!match) return null;
  const [, year, month, day, hour, minute, second = "00", fraction = ""] =
    match;
  if (
    +year < 1 ||
    +month < 1 ||
    +month > 12 ||
    +day < 1 ||
    +day > daysInMonth(+year, +month - 1) ||
    +hour > 23 ||
    +minute > 59 ||
    +second > 59
  )
    return null;
  const date = new Date(value);
  if (!Number.isFinite(date.getTime())) return null;
  return {
    date: dateKey(date.getUTCFullYear(), date.getUTCMonth(), date.getUTCDate()),
    hour: pad(date.getUTCHours()),
    minute: pad(date.getUTCMinutes()),
    second: pad(date.getUTCSeconds()),
    fraction,
  };
}

export function updateUtc(
  value: unknown,
  patch: Partial<{
    date: string;
    hour: string;
    minute: string;
    second: string;
  }>,
): string {
  const current = utcParts(value);
  const parts = {
    date: "",
    hour: "00",
    minute: "00",
    second: "00",
    fraction: "",
    ...current,
    ...patch,
  };
  // Keep imported subsecond precision until the seconds control is explicitly changed.
  if (patch.second !== undefined) parts.fraction = "";
  return parts.date
    ? `${parts.date}T${parts.hour}:${parts.minute}:${parts.second}${parts.fraction}Z`
    : "";
}

export function moveDate(key: string, days: number): string {
  const date = new Date(`${key}T00:00:00Z`);
  date.setUTCDate(date.getUTCDate() + days);
  return dateKey(date.getUTCFullYear(), date.getUTCMonth(), date.getUTCDate());
}

export function moveMonth(key: string, months: number): string {
  const date = new Date(`${key}T00:00:00Z`),
    day = date.getUTCDate();
  date.setUTCDate(1);
  date.setUTCMonth(date.getUTCMonth() + months);
  return dateKey(
    date.getUTCFullYear(),
    date.getUTCMonth(),
    Math.min(day, daysInMonth(date.getUTCFullYear(), date.getUTCMonth())),
  );
}
