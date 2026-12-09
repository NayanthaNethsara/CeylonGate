import { useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "react-router";
import { Button } from "@/components/ui/button";
import { clearStoredAuth } from "@/lib/auth";
import { useI18n } from "@/lib/i18n/context";

export function SignOutButton({ className }: { className?: string }) {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { t } = useI18n();
  return (
    <Button
      variant="ghost"
      size="sm"
      className={className}
      onClick={() => {
        navigate("/login", { replace: true });
        clearStoredAuth();
        queryClient.clear();
      }}
    >
      {t("common.signOut")}
    </Button>
  );
}
