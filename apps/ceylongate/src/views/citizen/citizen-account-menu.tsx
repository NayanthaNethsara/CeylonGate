import { useState } from "react";
import { NavLink } from "react-router";
import { SettingsIcon, UserIcon } from "lucide-react";
import { SignOutButton } from "@/components/sign-out-button";
import { Button } from "@/components/ui/button";
import { Popover, PopoverContent, PopoverTitle, PopoverTrigger } from "@/components/ui/popover";
import { maskNic } from "@/lib/format";
import { useI18n } from "@/lib/i18n/context";
import { cn } from "@/lib/utils";

function initials(name: string | undefined): string {
  if (!name) return "?";
  const parts = name.trim().split(/\s+/);
  return (
    (parts[0]?.[0] ?? "") + (parts.length > 1 ? (parts.at(-1)?.[0] ?? "") : "")
  ).toUpperCase();
}

const menuLinkClass = ({ isActive }: { isActive: boolean }) =>
  cn(
    "flex items-center gap-2.5 px-4 py-2.5 text-sm text-foreground hover:bg-muted",
    isActive && "bg-muted font-medium",
  );

/** Avatar button in the citizen header; opens profile, settings and sign out. */
export function CitizenAccountMenu({ name, nic }: { name?: string; nic?: string }) {
  const { t } = useI18n();
  const [open, setOpen] = useState(false);
  const close = () => setOpen(false);

  return (
    <Popover open={open} onOpenChange={setOpen}>
      <PopoverTrigger
        render={
          <Button
            type="button"
            variant="ghost"
            size="sm"
            aria-label={t("nav.account")}
            className="gap-2 px-1.5 tracking-normal normal-case"
          />
        }
      >
        <span
          aria-hidden="true"
          className="flex size-7 items-center justify-center bg-foreground text-[11px] font-semibold text-background"
        >
          {initials(name)}
        </span>
        {name && (
          <span className="hidden max-w-[14ch] truncate text-sm font-medium xl:inline">{name}</span>
        )}
      </PopoverTrigger>
      <PopoverContent className="w-64">
        <div className="flex flex-col gap-0.5 border-b border-border/60 px-4 py-3">
          <PopoverTitle className="truncate">{name ?? "—"}</PopoverTitle>
          {nic && (
            <span className="font-mono text-xs text-muted-foreground">
              {t("common.nicLabel")} {maskNic(nic)}
            </span>
          )}
        </div>
        <nav aria-label={t("nav.account")} className="flex flex-col py-1">
          <NavLink to="/citizen/profile" className={menuLinkClass} onClick={close}>
            <UserIcon className="size-4 text-muted-foreground" aria-hidden="true" />
            {t("nav.profile")}
          </NavLink>
          <NavLink to="/citizen/settings" className={menuLinkClass} onClick={close}>
            <SettingsIcon className="size-4 text-muted-foreground" aria-hidden="true" />
            {t("nav.settings")}
          </NavLink>
        </nav>
        <div className="border-t border-border/60 p-1">
          <SignOutButton className="w-full justify-start px-3" />
        </div>
      </PopoverContent>
    </Popover>
  );
}
