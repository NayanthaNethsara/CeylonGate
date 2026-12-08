import { useState } from "react";
import { Link, useLocation } from "react-router";
import { ChevronDownIcon, TrainFrontIcon, TreesIcon, type LucideIcon } from "lucide-react";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { useI18n } from "@/lib/i18n/context";
import type { TranslationKey } from "@/lib/i18n/types";
import { cn } from "@/lib/utils";

const SERVICES: {
  to: string;
  icon: LucideIcon;
  titleKey: TranslationKey;
  departmentKey: TranslationKey;
}[] = [
  {
    to: "/citizen/services/railways",
    icon: TrainFrontIcon,
    titleKey: "services.railways.title",
    departmentKey: "services.railways.department",
  },
  {
    to: "/citizen/services/wildlife",
    icon: TreesIcon,
    titleKey: "services.wildlife.title",
    departmentKey: "services.wildlife.department",
  },
];

/** "Services" entry in the citizen nav: opens a list of services to jump straight in. */
export function ServicesMenu() {
  const { t } = useI18n();
  const { pathname } = useLocation();
  const [open, setOpen] = useState(false);
  const isActive = pathname.startsWith("/citizen/services");

  return (
    <Popover open={open} onOpenChange={setOpen}>
      <PopoverTrigger
        openOnHover
        delay={100}
        closeDelay={150}
        className={cn(
          "inline-flex items-center gap-1 border-b-2 py-1 text-sm font-medium whitespace-nowrap transition-colors outline-none focus-visible:ring-2 focus-visible:ring-ring",
          isActive
            ? "border-primary text-foreground"
            : "border-transparent text-muted-foreground hover:text-foreground",
        )}
      >
        {t("nav.services")}
        <ChevronDownIcon className={cn("size-3.5", open && "rotate-180")} aria-hidden="true" />
      </PopoverTrigger>
      <PopoverContent align="start" className="w-[min(340px,calc(100vw-1rem))] py-1">
        <ul className="flex flex-col">
          {SERVICES.map((service) => {
            const Icon = service.icon;
            const current = pathname === service.to;
            return (
              <li key={service.to}>
                <Link
                  to={service.to}
                  onClick={() => setOpen(false)}
                  aria-current={current ? "page" : undefined}
                  className={cn(
                    "flex items-start gap-3 px-4 py-3 hover:bg-muted",
                    current && "bg-muted",
                  )}
                >
                  <Icon
                    className="mt-0.5 size-4 shrink-0 text-muted-foreground"
                    aria-hidden="true"
                  />
                  <span className="flex flex-col gap-0.5">
                    <span className="text-sm font-medium text-foreground">
                      {t(service.titleKey)}
                    </span>
                    <span className="text-xs text-muted-foreground">
                      {t(service.departmentKey)}
                    </span>
                  </span>
                </Link>
              </li>
            );
          })}
        </ul>
        <div className="border-t border-border/60 px-4 py-2.5">
          <Link
            to="/citizen/services"
            onClick={() => setOpen(false)}
            className="text-xs font-medium text-primary underline-offset-4 hover:underline"
          >
            {t("nav.allServices")}
          </Link>
        </div>
      </PopoverContent>
    </Popover>
  );
}
