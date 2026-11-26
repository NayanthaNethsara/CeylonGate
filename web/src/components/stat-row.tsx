import { cn } from "@/lib/utils";

export type Stat = {
  value: string;
  label: string;
  tone?: "default" | "primary" | "problem";
};

const valueTones = {
  default: "text-foreground",
  primary: "text-primary",
  problem: "text-destructive",
};

export function StatRow({ stats }: { stats: Stat[] }) {
  return (
    <dl
      className={cn(
        "grid grid-cols-2 gap-y-6",
        stats.length === 5 ? "lg:grid-cols-5" : "lg:grid-cols-4",
      )}
    >
      {stats.map((stat, index) => (
        <div
          key={stat.label}
          className={cn(
            "flex flex-col-reverse justify-end gap-1 px-4 lg:px-6",
            index % 2 === 1 && "border-l",
            index > 0 && "lg:border-l",
            index === 0 && "pl-0 lg:pl-0",
            index > 0 && index % 2 === 0 && "pl-0 lg:pl-6",
          )}
        >
          <dt className="text-sm">{stat.label}</dt>
          <dd
            className={cn(
              "font-heading text-[32px] leading-none font-bold tracking-tight sm:text-[42px]",
              stats.length === 5 && "lg:text-[34px]",
              valueTones[stat.tone ?? "default"],
            )}
          >
            {stat.value}
          </dd>
        </div>
      ))}
    </dl>
  );
}
