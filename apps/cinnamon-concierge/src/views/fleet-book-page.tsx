import { useState, type FormEvent } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import {
  CarFrontIcon,
  Loader2Icon,
  ShieldCheckIcon,
  TrainFrontIcon,
  TreesIcon,
} from "lucide-react";
import { useNavigate } from "react-router";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Textarea } from "@/components/ui/textarea";
import { requestFleetRide } from "@/lib/api";
import { useStoredAuth } from "@/lib/auth";
import { useConcierge } from "@/lib/concierge-context";

const PRESETS = [
  {
    icon: TrainFrontIcon,
    label: "Station drop-off",
    text: "Drop me at Kandy station for train 1005 tomorrow, pick me up from Cinnamon Citadel",
  },
  {
    icon: TreesIcon,
    label: "Safari transfer",
    text: "Yala block 1 morning safari tomorrow, pick us up from Tissamaharama, 3 people",
  },
];

export function FleetBookPage() {
  const auth = useStoredAuth();
  const { openSignIn } = useConcierge();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [message, setMessage] = useState("");

  const request = useMutation({
    mutationFn: (text: string) => requestFleetRide(auth?.accessToken ?? null, text),
    onSuccess: (ride) => {
      void queryClient.invalidateQueries({ queryKey: ["fleet-rides"] });
      void navigate(`/fleet/rides/${ride.ride_id}`);
    },
  });

  function submit(event: FormEvent) {
    event.preventDefault();
    if (!auth?.accessToken) {
      openSignIn();
      return;
    }
    if (message.trim()) {
      request.mutate(message.trim());
    }
  }

  return (
    <main className="mx-auto flex w-full max-w-4xl flex-1 flex-col gap-4 px-4 py-6 sm:px-6">
      <div className="flex flex-col gap-1">
        <h2 className="text-2xl font-semibold tracking-tight">Cinnamon Vehicle Fleet</h2>
        <p className="text-sm text-muted-foreground">
          Say which train or safari you need to make. Your pickup is timed from live CeylonGate
          government data and adjusts automatically on delays or closures.
        </p>
      </div>

      <Card>
        <CardContent className="flex flex-col gap-3">
          <div className="grid gap-2 sm:grid-cols-2">
            {PRESETS.map(({ icon: Icon, label, text }) => (
              <button
                key={label}
                type="button"
                onClick={() => setMessage(text)}
                className="flex items-start gap-3 border border-border bg-muted/40 p-3 text-left transition-colors hover:border-foreground/40"
              >
                <Icon className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
                <span className="flex flex-col gap-0.5">
                  <span className="text-sm font-medium">{label}</span>
                  <span className="text-xs text-muted-foreground">{text}</span>
                </span>
              </button>
            ))}
          </div>
          <form onSubmit={submit} className="flex flex-col gap-2">
            <label htmlFor="ride-message" className="sr-only">
              Ride request
            </label>
            <Textarea
              id="ride-message"
              value={message}
              onChange={(event) => setMessage(event.target.value)}
              placeholder="Drop me at Kandy station for train 1005 tomorrow"
              rows={2}
            />
            {auth ? (
              <Button type="submit" disabled={request.isPending || !message.trim()}>
                {request.isPending ? (
                  <Loader2Icon className="animate-spin" aria-hidden="true" />
                ) : (
                  <CarFrontIcon aria-hidden="true" />
                )}
                Request Cinnamon fleet ride
              </Button>
            ) : (
              <Button type="button" onClick={openSignIn}>
                <ShieldCheckIcon aria-hidden="true" />
                Sign in to request ride
              </Button>
            )}
          </form>
        </CardContent>
      </Card>

      {request.error && (
        <Alert variant="destructive">
          <AlertDescription>{request.error.message}</AlertDescription>
        </Alert>
      )}
    </main>
  );
}
