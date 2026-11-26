import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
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
    <div
      className={cn(
        "grid grid-cols-2 gap-3",
        stats.length === 5 ? "lg:grid-cols-5" : "lg:grid-cols-4",
      )}
    >
      {stats.map((stat) => (
        <Card key={stat.label} size="sm">
          <CardHeader>
            <CardDescription>{stat.label}</CardDescription>
            <CardTitle
              className={cn(
                "text-2xl font-bold tracking-tight tabular-nums group-data-[size=sm]/card:text-2xl",
                valueTones[stat.tone ?? "default"],
              )}
            >
              {stat.value}
            </CardTitle>
          </CardHeader>
        </Card>
      ))}
    </div>
  );
}
