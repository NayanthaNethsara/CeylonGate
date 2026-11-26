import type { ReactNode } from "react";
import {
  Card,
  CardAction,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { cn } from "@/lib/utils";

export function SectionCard({
  title,
  description,
  action,
  className,
  contentClassName,
  children,
}: {
  title: ReactNode;
  description?: ReactNode;
  action?: ReactNode;
  className?: string;
  contentClassName?: string;
  children: ReactNode;
}) {
  return (
    <Card className={className}>
      <CardHeader>
        <CardTitle>{title}</CardTitle>
        {description && <CardDescription>{description}</CardDescription>}
        {action && <CardAction>{action}</CardAction>}
      </CardHeader>
      <CardContent className={contentClassName}>{children}</CardContent>
    </Card>
  );
}

export type KeyValue = {
  label: ReactNode;
  value: ReactNode;
  tone?: "default" | "primary" | "problem";
  mono?: boolean;
};

const valueTones = {
  default: "text-foreground",
  primary: "font-semibold text-primary",
  problem: "font-semibold text-destructive",
};

export function KeyValueList({ items, className }: { items: KeyValue[]; className?: string }) {
  return (
    <dl className={cn("flex flex-col divide-y", className)}>
      {items.map((item, index) => (
        <div key={index} className="flex flex-wrap justify-between gap-x-3 gap-y-1 py-2.5">
          <dt>{item.label}</dt>
          <dd
            className={cn(
              "text-right",
              valueTones[item.tone ?? "default"],
              item.mono && "break-all",
            )}
          >
            {item.value}
          </dd>
        </div>
      ))}
    </dl>
  );
}
