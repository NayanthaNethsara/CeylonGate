import type { ReactNode } from "react";
import { Badge } from "@/components/ui/badge";
import { StaffPortal } from "@/views/staff/staff-portal";

export function AdminPortal({ live = false, children }: { live?: boolean; children: ReactNode }) {
  return (
    <StaffPortal
      actions={
        live && (
          <Badge variant="outline" className="gap-1.5 text-primary">
            <span aria-hidden="true" className="size-2 animate-pulse rounded-full bg-primary" />
            Live
          </Badge>
        )
      }
    >
      {children}
    </StaffPortal>
  );
}
