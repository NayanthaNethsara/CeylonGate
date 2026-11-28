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
  "railways:read": "Search Sri Lanka Railways seat availability and schedules",
  "railways:book": "Book railway seats for you, with your consent",
  "wildlife:read": "Read live Yala National Park block openings and alerts",
  "wildlife:book": "Book Yala safari permits for you, with your consent",
  "immigration:eta.submit": "Submit ETA applications via the Sovereign Agent (outcome only)",
};

export function ConsentDialog({
  open,
  onOpenChange,
  onConfirm,
  onDemoSignIn,
  identityServerReady,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onConfirm: () => void;
  onDemoSignIn: () => void;
  identityServerReady: boolean;
}) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>Allow Cinnamon Life to use government services for you</DialogTitle>
          <DialogDescription>
            You sign in with the Government of Sri Lanka, not with the hotel. Every booking uses
            single-purpose consent and is recorded with your identity and our agent's identity.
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
            outcomes only.
          </AlertDescription>
        </Alert>

        <DialogFooter>
          <DialogClose render={<Button variant="outline" />}>Cancel</DialogClose>
          {identityServerReady ? (
            <Button type="button" onClick={onConfirm}>
              Continue to government sign-in
            </Button>
          ) : (
            <Button type="button" onClick={onDemoSignIn}>
              Continue as demo guest (Anna Müller)
            </Button>
          )}
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
