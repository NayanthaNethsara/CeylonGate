import { useState, type FormEvent } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { CarFrontIcon, Loader2Icon, TrainFrontIcon, TreesIcon } from "lucide-react";
import { useNavigate } from "react-router";
import { PageHeader } from "@/components/page-header";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Textarea } from "@/components/ui/textarea";
import { requestRide } from "@/lib/api";
import { useToken } from "@/lib/session";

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

export function BookPage() {
  const token = useToken();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [message, setMessage] = useState("");

  const request = useMutation({
    mutationFn: (text: string) => requestRide(token!, text),
    onSuccess: (ride) => {
      void queryClient.invalidateQueries({ queryKey: ["rides"] });
      void navigate(`/rides/${ride.ride_id}`);
    },
  });

  function submit(event: FormEvent) {
    event.preventDefault();
    if (message.trim()) {
      request.mutate(message.trim());
    }
  }

  return (
    <>
      <PageHeader
        title="Where to?"
        description="Say which train or safari you need to make. The pickup is timed from live government data."
      />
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
            <Button type="submit" disabled={request.isPending || !message.trim()}>
              {request.isPending ? (
                <Loader2Icon className="animate-spin" aria-hidden="true" />
              ) : (
                <CarFrontIcon aria-hidden="true" />
              )}
              Request ride
            </Button>
          </form>
        </CardContent>
      </Card>
      {request.error && (
        <Alert variant="destructive">
          <AlertDescription>{request.error.message}</AlertDescription>
        </Alert>
      )}
    </>
  );
}
