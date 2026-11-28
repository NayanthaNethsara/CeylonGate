import type { ReactNode } from "react";
import { Badge } from "@/components/ui/badge";
import { StaffPortal } from "@/views/staff/staff-portal";

export function AdminPortal({ live = false, children }: { live?: boolean; children: ReactNode }) {
  return (
    <StaffPortal
      footer="Prototype. Ministry systems are sandboxed."
      actions={
        live && (
          <Badge variant="outline" className="gap-1.5 text-primary">
            <span aria-hidden="true" className="size-1.5 animate-pulse bg-primary" />
            Live
          </Badge>
        )
      }
    >
      {children}
    </StaffPortal>
  );
}
