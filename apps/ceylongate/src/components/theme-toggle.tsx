import { MoonIcon, SunIcon } from "lucide-react";
import { Button } from "@/components/ui/button";
import { useI18n } from "@/lib/i18n/context";

import { setStoredTheme, useTheme } from "@/lib/theme";

export function ThemeToggle() {
  const theme = useTheme();
  const { t } = useI18n();
  const isDark = theme === "dark";

  return (
    <Button
      type="button"
      variant="outline"
      size="sm"
      aria-label={isDark ? t("common.switchToLight") : t("common.switchToDark")}
      aria-pressed={isDark}
      onClick={() => setStoredTheme(isDark ? "light" : "dark")}
      className="px-2.5 text-foreground"
    >
      {isDark ? <SunIcon aria-hidden="true" /> : <MoonIcon aria-hidden="true" />}
      <span className="hidden sm:inline">{isDark ? t("common.light") : t("common.dark")}</span>
    </Button>
  );
}
