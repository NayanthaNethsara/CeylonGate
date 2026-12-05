export const CLASS_CHOICES = [
  { value: "first", label: "1st class" },
  { value: "second", label: "2nd class" },
  { value: "observation", label: "Observation" },
];

export const todayIso = () => new Date().toISOString().slice(0, 10);

export const addDaysIso = (days: number) => {
  const date = new Date();
  date.setDate(date.getDate() + days);
  return date.toISOString().slice(0, 10);
};

export function parseStops(raw: string): string[] {
  return raw
    .split(",")
    .map((item) => item.trim())
    .filter(Boolean);
}

export function formatFares(fares: Record<string, number>): string {
  const order = [
    ["first", "1st"],
    ["second", "2nd"],
    ["observation", "Obs"],
  ];
  return order
    .filter(([key]) => fares[key] !== undefined)
    .map(([key, label]) => `${label}: ${fares[key].toLocaleString()}`)
    .join(" · ");
}
