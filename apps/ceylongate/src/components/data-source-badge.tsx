import { Badge } from "@/components/ui/badge";

export function DataSourceBadge({ live }: { live: boolean }) {
  return live ? (
    <Badge variant="secondary" className="gap-1.5 text-primary">
      <span aria-hidden="true" className="size-1.5 bg-primary" />
      Live
    </Badge>
  ) : (
    <Badge variant="outline">Demo data</Badge>
  );
}
