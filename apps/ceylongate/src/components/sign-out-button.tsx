import { useNavigate } from "react-router";
import { Button } from "@/components/ui/button";
import { clearStoredAuth } from "@/lib/auth";

export function SignOutButton() {
  const navigate = useNavigate();
  return (
    <Button
      variant="ghost"
      size="sm"
      onClick={() => {
        clearStoredAuth();
        navigate("/login");
      }}
    >
      Sign out
    </Button>
  );
}
