const COLOMBO_TZ = "Asia/Colombo";

const timeFormatter = new Intl.DateTimeFormat("en-GB", {
  timeZone: COLOMBO_TZ,
  hour: "2-digit",
  minute: "2-digit",
  hour12: false,
});

const dateFormatter = new Intl.DateTimeFormat("en-GB", {
  timeZone: COLOMBO_TZ,
  weekday: "short",
  day: "numeric",
  month: "short",
});

const dateTimeFormatter = new Intl.DateTimeFormat("en-GB", {
  timeZone: COLOMBO_TZ,
  day: "numeric",
  month: "short",
  hour: "2-digit",
  minute: "2-digit",
  hour12: false,
});

function parseDateValue(value: string): Date | null {
  const normalized = /^\d{4}-\d{2}-\d{2}$/.test(value) ? `${value}T00:00:00+05:30` : value;
  const parsed = new Date(normalized);
  return Number.isNaN(parsed.getTime()) ? null : parsed;
}

export function padIndex(index: number): string {
  return String(index + 1).padStart(2, "0");
}

export function formatColomboTime(iso: string | null | undefined): string {
  if (!iso) return "—";
  const parsed = parseDateValue(iso);
  return parsed ? timeFormatter.format(parsed) : iso;
}

export function formatColomboDate(isoOrDate: string | null | undefined): string {
  if (!isoOrDate) return "—";
  const parsed = parseDateValue(isoOrDate);
  return parsed ? dateFormatter.format(parsed) : isoOrDate;
}

export function formatColomboDateTime(iso: string | null | undefined): string {
  if (!iso) return "—";
  const parsed = parseDateValue(iso);
  return parsed ? dateTimeFormatter.format(parsed) : iso;
}

export function formatRelativeDue(iso: string | null | undefined): string {
  if (!iso) return "No deadline";
  const parsed = parseDateValue(iso);
  if (!parsed) return iso;
  const diffMinutes = Math.round((parsed.getTime() - Date.now()) / 60_000);
  if (diffMinutes <= 0) return "Due now";
  if (diffMinutes < 60) return `due in ${diffMinutes} min`;
  const hours = Math.floor(diffMinutes / 60);
  const mins = diffMinutes % 60;
  if (hours < 24) return mins > 0 ? `due in ${hours} h ${mins} min` : `due in ${hours} h`;
  const days = Math.round(hours / 24);
  return `due in ${days} d`;
}

export function colomboDateInput(offsetDays = 0): string {
  const target = new Date(Date.now() + offsetDays * 86_400_000);
  return new Intl.DateTimeFormat("en-CA", {
    timeZone: COLOMBO_TZ,
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).format(target);
}

export function maskNic(nic: string | null | undefined): string {
  if (!nic) return "";
  return `••••${nic.slice(-4)}`;
}
