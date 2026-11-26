import { CheckIcon, InfoIcon } from "lucide-react";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogClose,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import {
  Item,
  ItemContent,
  ItemDescription,
  ItemGroup,
  ItemMedia,
  ItemTitle,
} from "@/components/ui/item";
import { REQUESTED_PUBLIC_SCOPES } from "@/lib/auth";

const scopeDescriptions: Record<string, string> = {
  "mcp:read_wildlife": "Read live Yala National Park block openings and alerts",
  "mcp:read_trains": "Search Sri Lanka Railways seat availability and schedules",
  "mcp:book_train": "Book railway seats for you, with your consent",
  "mcp:issue_permit": "Book Yala safari permits for you, with your consent",
};

export function ConsentDialog({
  open,
  onOpenChange,
  onConfirm,
  identityServerReady,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onConfirm: () => void;
  identityServerReady: boolean;
}) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>Allow Cinnamon Life to use government services for you</DialogTitle>
          <DialogDescription>
            You sign in with the Government of Sri Lanka, not with the hotel. The hotel gets
            short-lived access to these services only, and every booking is recorded with your
            identity and our agent's identity.
          </DialogDescription>
        </DialogHeader>

        <ItemGroup className="gap-2">
          {REQUESTED_PUBLIC_SCOPES.map((scope) => (
            <Item key={scope} variant="outline" size="sm">
              <ItemMedia variant="icon">
                <CheckIcon className="text-success" aria-hidden="true" />
              </ItemMedia>
              <ItemContent>
                <ItemTitle>{scope}</ItemTitle>
                <ItemDescription>
                  {scopeDescriptions[scope] ?? "CeylonGate public service"}
                </ItemDescription>
              </ItemContent>
            </Item>
          ))}
        </ItemGroup>

        <Alert>
          <InfoIcon aria-hidden="true" />
          <AlertDescription>
            Ministry records stay with the government. The hotel receives booking numbers and
            outcomes only. Each confirmed booking costs the hotel LKR 50, not you.
          </AlertDescription>
        </Alert>

        {!identityServerReady && (
          <Alert variant="destructive">
            <AlertDescription>
              The identity server is not configured. Set the WSO2 values in .env to sign in.
            </AlertDescription>
          </Alert>
        )}

        <DialogFooter>
          <DialogClose render={<Button variant="outline" />}>Cancel</DialogClose>
          <Button onClick={onConfirm} disabled={!identityServerReady}>
            Continue to government sign-in
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
