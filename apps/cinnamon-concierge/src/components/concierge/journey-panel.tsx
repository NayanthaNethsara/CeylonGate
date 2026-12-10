import {
  BedDoubleIcon,
  CarFrontIcon,
  CheckIcon,
  CircleCheckIcon,
  ClockIcon,
  ExternalLinkIcon,
  Loader2Icon,
  PawPrintIcon,
  StampIcon,
  TicketIcon,
  TrainFrontIcon,
  TriangleAlertIcon,
  type LucideIcon,
} from "lucide-react";
import { Link } from "react-router";
import { cn } from "cn";
import { Button, buttonVariants } from "@/components/ui/button";
import type { BookingRecord, PlanItem, TaskStatus, TripStateResponse } from "@/lib/api";

type Service = PlanItem["source"] | BookingRecord["source"];

const SERVICES: Record<
  Service,
  { label: string; icon: LucideIcon; text: string; bg: string; ring: string }
> = {
  hotel: {
    label: "Hotel",
    icon: BedDoubleIcon,
    text: "text-svc-hotel",
    bg: "bg-svc-hotel/10",
    ring: "ring-svc-hotel/25",
  },
  railways: {
    label: "Railways",
    icon: TrainFrontIcon,
    text: "text-svc-rail",
    bg: "bg-svc-rail/10",
    ring: "ring-svc-rail/25",
  },
  wildlife: {
    label: "Wildlife",
    icon: PawPrintIcon,
    text: "text-svc-wildlife",
    bg: "bg-svc-wildlife/10",
    ring: "ring-svc-wildlife/25",
  },
  immigration: {
    label: "Immigration",
    icon: StampIcon,
    text: "text-svc-immigration",
    bg: "bg-svc-immigration/10",
    ring: "ring-svc-immigration/25",
  },
  fleet: {
    label: "Fleet",
    icon: CarFrontIcon,
    text: "text-svc-fleet",
    bg: "bg-svc-fleet/10",
    ring: "ring-svc-fleet/25",
  },
};

type StepState = "done" | "current" | "upcoming" | "error";

const ACTIVE_TASK_STATES = new Set(["submitted", "working", "input-required"]);
const FAILED_TASK_STATES = new Set(["rejected", "failed", "canceled", "cancelled"]);

/** Derives display-only progress from the trip state returned by the agent. */
function deriveSteps(trip: TripStateResponse | null): { label: string; state: StepState }[] {
  const hasPlan = Boolean(trip && trip.plan.length > 0);
  const consent = trip?.consent?.status;
  const consentApproved = consent === "approved";
  const hasBookings = Boolean(trip && trip.bookings.length > 0);
  const tasks = trip?.tasks ?? [];
  const tasksFailed = tasks.some((task) => FAILED_TASK_STATES.has(task.state));
  const tasksActive = tasks.some((task) => ACTIVE_TASK_STATES.has(task.state));
  const tasksDone = tasks.length > 0 && tasks.every((task) => task.state === "completed");

  const plan: StepState = hasPlan ? "done" : "current";
  const consentStep: StepState = !consent
    ? hasPlan
      ? "current"
      : "upcoming"
    : consentApproved
      ? "done"
      : consent === "pending"
        ? "current"
        : "error";
  const book: StepState = hasBookings ? "done" : consentApproved ? "current" : "upcoming";
  const eta: StepState = tasksFailed
    ? "error"
    : tasksDone
      ? "done"
      : tasksActive || hasBookings
        ? "current"
        : "upcoming";

  return [
    { label: "Plan", state: plan },
    { label: "Consent", state: consentStep },
    { label: "Book", state: book },
    { label: "ETA", state: eta },
  ];
}

const STEP_STATE_TEXT: Record<StepState, string> = {
  done: " (complete)",
  current: " (in progress)",
  upcoming: " (not started)",
  error: " (needs attention)",
};

/** Trip progress: done, current and upcoming steps along one line. */
function Stepper({ trip }: { trip: TripStateResponse | null }) {
  const steps = deriveSteps(trip);
  return (
    <ol className="relative grid grid-cols-4" aria-label="Trip progress">
      <span
        aria-hidden="true"
        className="absolute top-[7px] right-[calc(25%-15px)] left-0 h-px bg-border"
      />
      {steps.map((step, index) => (
        <li key={step.label} className="relative flex flex-col items-start gap-2">
          <span
            aria-hidden="true"
            className={cn(
              "flex size-[15px] items-center justify-center rounded-full transition-[background-color,box-shadow] duration-500",
              step.state === "done" && "bg-foreground text-background",
              step.state === "current" && "bg-brand ring-4 ring-brand/20",
              step.state === "upcoming" && "border-2 border-input bg-background",
              step.state === "error" && "bg-destructive text-background",
            )}
          >
            {step.state === "done" && <CheckIcon className="size-2.5" strokeWidth={3.5} />}
          </span>
          <span
            className={cn(
              "text-sm",
              step.state === "upcoming" ? "text-muted-foreground" : "font-medium text-foreground",
              step.state === "error" && "text-destructive",
            )}
          >
            <span className="sr-only">Step {index + 1}: </span>
            {step.label}
            <span className="sr-only">{STEP_STATE_TEXT[step.state]}</span>
          </span>
        </li>
      ))}
    </ol>
  );
}

function SectionTitle({ children, hint, id }: { children: string; hint?: string; id?: string }) {
  return (
    <div className="flex items-baseline justify-between gap-2">
      <h3 id={id} className="text-[15px] font-semibold tracking-tight">
        {children}
      </h3>
      {hint && <span className="text-xs text-muted-foreground">{hint}</span>}
    </div>
  );
}

function ServiceNode({ source }: { source: Service }) {
  const service = SERVICES[source];
  const Icon = service.icon;
  return (
    <span
      className={cn(
        "relative z-10 flex size-8 shrink-0 items-center justify-center rounded-full bg-card ring-1",
        service.ring,
      )}
    >
      <span className={cn("absolute inset-0 rounded-full", service.bg)} />
      <Icon className={cn("relative size-4", service.text)} aria-hidden="true" />
    </span>
  );
}

function Timeline({ plan }: { plan: PlanItem[] }) {
  return (
    <ol className="relative flex flex-col gap-4">
      <span
        aria-hidden="true"
        className="absolute top-4 bottom-4 left-4 w-px -translate-x-1/2 bg-border"
      />
      {plan.map((item, index) => {
        const service = SERVICES[item.source];
        return (
          <li key={`${item.source}-${index}`} className="flex animate-rise gap-3">
            <ServiceNode source={item.source} />
            <div className="min-w-0 flex-1 pt-0.5">
              <span className={cn("text-xs font-medium", service.text)}>{service.label}</span>
              <p className="text-[15px] leading-snug font-medium text-foreground">{item.title}</p>
              <p className="mt-0.5 text-sm leading-relaxed text-muted-foreground">{item.detail}</p>
              {item.adapted_note && (
                <p className="mt-2 flex gap-2 rounded-lg border border-warning/25 bg-warning/8 px-2.5 py-2 text-xs leading-relaxed text-warning">
                  <TriangleAlertIcon className="mt-px size-3.5 shrink-0" aria-hidden="true" />
                  <span>
                    <span className="font-semibold">Route adjusted · </span>
                    {item.adapted_note}
                  </span>
                </p>
              )}
            </div>
          </li>
        );
      })}
    </ol>
  );
}

function EmptyJourney() {
  const preview: Service[] = ["hotel", "railways", "wildlife", "fleet", "immigration"];
  const copy: Record<Service, string> = {
    hotel: "Your stay in Colombo",
    railways: "Scenic rail seats",
    wildlife: "Safari permits & park blocks",
    fleet: "Station & safari transfers",
    immigration: "ETA for every traveller",
  };
  return (
    <div className="flex flex-col gap-4">
      <p className="text-sm leading-relaxed text-muted-foreground">
        Ask the concierge for a trip. Your itinerary builds here, and each step shows which service
        provides it.
      </p>
      <ol className="relative flex flex-col gap-3" aria-label="What the concierge can arrange">
        <span
          aria-hidden="true"
          className="absolute top-4 bottom-4 left-4 w-px -translate-x-1/2 border-l border-dashed border-border"
        />
        {preview.map((source) => (
          <li key={source} className="flex items-center gap-3 opacity-80">
            <ServiceNode source={source} />
            <span className="text-sm text-muted-foreground">{copy[source]}</span>
          </li>
        ))}
      </ol>
    </div>
  );
}

function taskTone(state: string) {
  if (state === "completed") return "bg-success/12 text-success";
  if (FAILED_TASK_STATES.has(state)) return "bg-destructive/10 text-destructive";
  if (state === "input-required") return "bg-warning/12 text-warning";
  return "bg-brand-soft text-foreground";
}

function TaskCard({ task }: { task: TaskStatus }) {
  const active = ACTIVE_TASK_STATES.has(task.state);
  return (
    <div className="rounded-xl border border-border bg-card p-3.5 text-sm">
      <div className="flex items-center justify-between gap-2">
        <span className="flex min-w-0 items-center gap-2">
          <ServiceNode source="immigration" />
          <span className="min-w-0">
            <span className="block text-sm font-medium text-foreground">ETA applications</span>
            <span className="block truncate font-mono text-xs text-muted-foreground">
              {task.task_id}
            </span>
          </span>
        </span>
        <span
          className={cn(
            "inline-flex h-6 shrink-0 items-center gap-1 rounded-full px-2.5 text-xs font-medium capitalize",
            taskTone(task.state),
          )}
        >
          {active && <Loader2Icon className="size-3 animate-spin" aria-hidden="true" />}
          {task.state.replace("-", " ")}
        </span>
      </div>
      {task.status_message && (
        <p className="mt-2 leading-relaxed text-muted-foreground">{task.status_message}</p>
      )}
      {task.travellers.length > 0 && (
        <ul className="mt-3 flex flex-col divide-y divide-border/60 border-t border-border/60">
          {task.travellers.map((traveller) => (
            <li
              key={traveller.traveller}
              className="flex items-center justify-between gap-2 py-2 last:pb-0"
            >
              <span className="flex min-w-0 items-center gap-2 text-foreground">
                {traveller.verified ? (
                  <CircleCheckIcon className="size-3.5 shrink-0 text-success" aria-hidden="true" />
                ) : (
                  <ClockIcon
                    className="size-3.5 shrink-0 text-muted-foreground"
                    aria-hidden="true"
                  />
                )}
                {traveller.traveller}
              </span>
              <span className="flex shrink-0 flex-col items-end text-right">
                <span className="font-medium text-foreground">
                  {traveller.status}
                  {traveller.verified ? <span className="text-success"> · verified</span> : null}
                </span>
                {traveller.eta_no ? (
                  <span className="tabular font-mono text-xs whitespace-nowrap text-muted-foreground">
                    {traveller.eta_no}
                  </span>
                ) : null}
              </span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

export function JourneyPanel({
  trip,
  consentHref,
  onCompleteBookings,
  isExecuting,
  onRequestRefund,
  isRequestingRefund,
}: {
  trip: TripStateResponse | null;
  consentHref: string | null;
  onCompleteBookings: () => void;
  isExecuting: boolean;
  onRequestRefund: (reference: string) => void;
  isRequestingRefund: boolean;
}) {
  const consent = trip?.consent;
  const consentPending = consent?.status === "pending";

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-col gap-5">
        <h2 className="text-2xl font-semibold tracking-tight">Your journey</h2>
        <Stepper trip={trip} />
      </div>

      {trip && trip.plan.length > 0 ? <Timeline plan={trip.plan} /> : <EmptyJourney />}

      {consent && (
        <section
          aria-labelledby="consent-heading"
          className={cn(
            "flex animate-rise flex-col gap-3 rounded-xl border p-4",
            consentPending ? "border-brand bg-brand-soft" : "border-border bg-card",
          )}
        >
          <div className="flex items-start justify-between gap-3">
            <div>
              <h3 id="consent-heading" className="text-base font-semibold tracking-tight">
                Government consent
              </h3>
              <p className="mt-1 text-sm leading-relaxed text-muted-foreground">
                Rail seats, safari permits and ETAs are booked only after you approve them on
                CeylonGate.
              </p>
            </div>
            <span
              className={cn(
                "inline-flex h-6 shrink-0 items-center rounded-full px-2.5 text-xs font-medium capitalize",
                consent.status === "approved"
                  ? "bg-success/12 text-success"
                  : consentPending
                    ? "bg-warning/12 text-warning"
                    : "bg-destructive/10 text-destructive",
              )}
            >
              {consent.status}
            </span>
          </div>
          {consent.consent_id && (
            <p className="font-mono text-xs text-muted-foreground">{consent.consent_id}</p>
          )}
          <div className="flex flex-col gap-2">
            {consentHref && consentPending && (
              <a
                href={consentHref}
                target="_blank"
                rel="noreferrer"
                className={buttonVariants({
                  className: "h-auto min-h-10 w-full py-2 text-center whitespace-normal",
                })}
              >
                Review consent on CeylonGate
                <ExternalLinkIcon aria-hidden="true" />
              </a>
            )}
            {trip.bookings.length === 0 && (
              <Button
                type="button"
                variant={consentPending ? "outline" : "default"}
                disabled={isExecuting}
                onClick={onCompleteBookings}
                className="h-auto min-h-10 w-full py-2 text-center whitespace-normal"
              >
                {isExecuting && <Loader2Icon className="animate-spin" aria-hidden="true" />}
                {isExecuting ? "Booking…" : "Consent approved — complete bookings"}
              </Button>
            )}
          </div>
        </section>
      )}

      {trip && (trip.bookings.length > 0 || trip.tasks.length > 0) && (
        <section aria-labelledby="bookings-heading" className="flex flex-col gap-3">
          <SectionTitle id="bookings-heading" hint="Live from CeylonGate">
            Bookings & ETA status
          </SectionTitle>
          {trip.bookings.map((booking) => {
            const service = SERVICES[booking.source];
            return (
              <div
                key={booking.reference}
                className={cn(
                  "relative flex animate-rise gap-3 overflow-hidden rounded-xl border bg-card p-3.5 text-xs",
                  booking.notice ? "items-start" : "items-center",
                  booking.status === "disrupted" || booking.status === "refund_rejected"
                    ? "border-destructive/40"
                    : "border-border",
                )}
              >
                <ServiceNode source={booking.source} />
                <div className="min-w-0 flex-1">
                  <div className="flex items-center justify-between gap-2">
                    <span className="tabular flex items-center gap-1.5 font-mono text-sm font-semibold text-foreground">
                      <TicketIcon className="size-3.5 text-muted-foreground" aria-hidden="true" />
                      {booking.source === "fleet" ? (
                        <Link
                          to={`/fleet/rides/${booking.reference}`}
                          className="text-foreground underline decoration-brand decoration-2 underline-offset-4"
                        >
                          {booking.reference}
                        </Link>
                      ) : (
                        booking.reference
                      )}
                    </span>
                    <span className={cn("text-xs font-medium", service.text)}>{service.label}</span>
                  </div>
                  <p className="mt-1 text-sm leading-relaxed text-muted-foreground">
                    {booking.summary}
                  </p>
                  {booking.notice && (
                    <div className="mt-2.5 flex flex-col gap-2 border-t border-border pt-2.5">
                      <p
                        className={cn(
                          "text-sm leading-relaxed",
                          booking.status === "disrupted" || booking.status === "refund_rejected"
                            ? "font-medium text-destructive"
                            : "text-foreground",
                        )}
                      >
                        {booking.notice}
                      </p>
                      {booking.status === "disrupted" && booking.source === "wildlife" && (
                        <Button
                          type="button"
                          size="sm"
                          variant="outline"
                          className="self-start"
                          disabled={isRequestingRefund}
                          onClick={() => onRequestRefund(booking.reference)}
                        >
                          {isRequestingRefund ? "Requesting…" : "Request refund"}
                        </Button>
                      )}
                    </div>
                  )}
                </div>
              </div>
            );
          })}
          {trip.tasks.map((task) => (
            <TaskCard key={task.task_id} task={task} />
          ))}
        </section>
      )}
    </div>
  );
}
