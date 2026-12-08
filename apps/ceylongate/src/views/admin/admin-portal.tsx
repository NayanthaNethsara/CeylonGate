import type { ReactNode } from "react";
import { Badge } from "@/components/ui/badge";
import { useI18n } from "@/lib/i18n/context";
import { StaffPortal } from "@/views/staff/staff-portal";

export function AdminPortal({ live = false, children }: { live?: boolean; children: ReactNode }) {
  const { t } = useI18n();
  return (
    <StaffPortal
      actions={
        live && (
          <Badge variant="outline" className="gap-1.5 text-primary">
            <span aria-hidden="true" className="size-2 animate-pulse rounded-full bg-primary" />
            {t("staff.nav.live")}
          </Badge>
        )
      }
    >
      {children}
    </StaffPortal>
  );
}
