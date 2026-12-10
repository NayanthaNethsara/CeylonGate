import { HorizonMark } from "@/components/app-sidebar";
import { ShieldCheckIcon } from "lucide-react";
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

export function SignInDialog({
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
        <DialogHeader className="gap-3">
          <HorizonMark className="size-10" />
          <DialogTitle>Sign in to plan your trip</DialogTitle>
          <DialogDescription>
            Sign in so the concierge can plan your itinerary and hold rooms for you.
          </DialogDescription>
        </DialogHeader>

        <Alert>
          <ShieldCheckIcon aria-hidden="true" className="text-success" />
          <AlertDescription>
            Train seats, safari permits and ETA submissions need your approval on CeylonGate before
            anything is booked. The hotel receives booking numbers and outcomes only.
          </AlertDescription>
        </Alert>

        <DialogFooter>
          <DialogClose render={<Button variant="outline" />}>Cancel</DialogClose>
          {identityServerReady ? (
            <Button type="button" onClick={onConfirm}>
              Continue to sign-in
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
