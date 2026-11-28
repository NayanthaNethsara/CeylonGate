import { useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "react-router";
import { Button } from "@/components/ui/button";
import { clearStoredAuth } from "@/lib/auth";

export function SignOutButton() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  return (
    <Button
      variant="ghost"
      size="sm"
      onClick={() => {
        navigate("/login", { replace: true });
        clearStoredAuth();
        queryClient.clear();
      }}
    >
      Sign out
    </Button>
  );
}
