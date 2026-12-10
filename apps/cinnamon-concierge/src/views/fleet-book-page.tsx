import { useState, type FormEvent } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import {
  AlertCircleIcon,
  ArrowRightIcon,
  CarFrontIcon,
  Loader2Icon,
  ShieldCheckIcon,
  TrainFrontIcon,
  TreesIcon,
} from "lucide-react";
import { useNavigate } from "react-router";
import { PageFrame, PageHeader } from "@/components/page-frame";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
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
    <PageFrame>
      <PageHeader
        title="Book a ride"
        description="Say which train or safari you need to make. Your pickup is timed from live CeylonGate government data and adjusts automatically on delays or closures."
      />

      <form
        onSubmit={submit}
        className="flex flex-col gap-1 rounded-[22px] border border-border bg-card p-2 shadow-[0_1px_2px_oklch(0.25_0.06_266/0.05),0_18px_40px_-20px_oklch(0.25_0.06_266/0.25)] transition-[border-color,box-shadow] focus-within:border-ring dark:shadow-[0_18px_40px_-20px_oklch(0_0_0/0.6)]"
      >
        <label htmlFor="ride-message" className="sr-only">
          Ride request
        </label>
        <Textarea
          id="ride-message"
          value={message}
          onChange={(event) => setMessage(event.target.value)}
          placeholder="Drop me at Kandy station for train 1005 tomorrow"
          rows={2}
          className="min-h-20 border-0 px-3 py-2.5 leading-6 placeholder:text-muted-foreground/70 hover:bg-transparent focus-visible:border-transparent focus-visible:bg-transparent focus-visible:ring-0 md:text-[15px]"
        />
        <div className="flex flex-wrap items-center justify-between gap-2 border-t border-border/60 px-2 pt-2">
          <span className="inline-flex items-center gap-1.5 text-xs text-muted-foreground">
            <TrainFrontIcon className="size-3.5" aria-hidden="true" />
            Follows live train &amp; park status
          </span>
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
        </div>
      </form>

      {request.error && (
        <Alert variant="destructive">
          <AlertCircleIcon aria-hidden="true" />
          <AlertDescription>{request.error.message}</AlertDescription>
        </Alert>
      )}

      <section aria-labelledby="presets-heading" className="flex flex-col gap-3">
        <h2 id="presets-heading" className="text-base font-semibold tracking-tight">
          Common requests
        </h2>
        <ul className="grid gap-x-6 sm:grid-cols-2">
          {PRESETS.map(({ icon: Icon, label, text }) => (
            <li key={label}>
              <button
                type="button"
                onClick={() => setMessage(text)}
                className="group flex h-full w-full items-start gap-3 border-t border-border py-4 text-left transition-colors hover:border-brand/50 focus-visible:rounded-md"
              >
                <Icon className="mt-1 size-[18px] shrink-0 text-svc-fleet" aria-hidden="true" />
                <span className="flex min-w-0 flex-1 flex-col gap-1">
                  <span className="font-heading text-base font-semibold tracking-tight">
                    {label}
                  </span>
                  <span className="text-sm leading-relaxed text-muted-foreground">{text}</span>
                </span>
                <ArrowRightIcon
                  className="mt-1 size-4 shrink-0 text-muted-foreground transition-transform group-hover:translate-x-0.5 group-hover:text-foreground"
                  aria-hidden="true"
                />
              </button>
            </li>
          ))}
        </ul>
      </section>
    </PageFrame>
  );
}
