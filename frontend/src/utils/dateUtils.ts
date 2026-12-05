import { format, formatDistanceToNowStrict, isValid, parseISO } from "date-fns";

export function toDate(value: string | Date): Date {
  return value instanceof Date ? value : parseISO(value);
}

/** "12 Nov 2026" */
export function formatDate(value: string | Date | null): string {
  if (!value) return "—";
  const date = toDate(value);
  return isValid(date) ? format(date, "d MMM yyyy") : "—";
}

/** "12 Nov 2026, 14:05" */
export function formatDateTime(value: string | Date | null): string {
  if (!value) return "—";
  const date = toDate(value);
  return isValid(date) ? format(date, "d MMM yyyy, HH:mm") : "—";
}

/** "3 days ago" */
export function formatRelative(value: string | Date | null): string {
  if (!value) return "—";
  const date = toDate(value);
  return isValid(date) ? `${formatDistanceToNowStrict(date)} ago` : "—";
}

/** "09:41" */
export function formatTime(value: string | Date | null): string {
  if (!value) return "";
  const date = toDate(value);
  return isValid(date) ? format(date, "HH:mm") : "";
}

/** "November 2026" — used for timeline month grouping. */
export function formatMonth(value: string | Date): string {
  const date = toDate(value);
  return isValid(date) ? format(date, "MMMM yyyy") : "—";
}

/** yyyy-MM-dd, safe for input[type=date] comparisons. */
export function formatDayKey(value: string | Date): string {
  const date = toDate(value);
  return isValid(date) ? format(date, "yyyy-MM-dd") : "";
}

/** "Mon" — short weekday label for chart axes. */
export function formatWeekday(value: string): string {
  const date = parseISO(value);
  return isValid(date) ? format(date, "EEE") : value;
}
