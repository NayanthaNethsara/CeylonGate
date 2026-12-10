import {
  BedDoubleIcon,
  BotIcon,
  CarFrontIcon,
  CheckIcon,
  CircleAlertIcon,
  CircleCheckIcon,
  ClockIcon,
  ExternalLinkIcon,
  Loader2Icon,
  MoonIcon,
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
import type {
  AgentJob,
  Leg,
  Source,
  Stage,
  TaskStatus,
  TripDay,
  TripStateResponse,
} from "@/lib/api";
import { formatLkr } from "@/lib/fleet";
import { ProtocolTrace } from "@/components/protocol-trace";

type Service = Source;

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

const ACTIVE_TASK_STATES = new Set(["submitted", "working", "input-required"]);
const FAILED_TASK_STATES = new Set(["rejected", "failed", "canceled", "cancelled"]);

const STEPS = [{ label: "Plan" }, { label: "Hold" }, { label: "Approve" }, { label: "Book" }];
const STAGE_ORDER: Stage[] = ["gather", "proposed", "awaiting_consent", "booking", "booked"];

/** Plan, hold, approve on CeylonGate, book: where this trip stands. */
function Stepper({ stage }: { stage: Stage }) {
  const at = STAGE_ORDER.indexOf(stage);
  const states = STEPS.map((_step, index) => {
    // Step i is done once the trip has moved past it: Plan at "proposed", Book at "booked".
    const doneAt = index + 1;
    if (at >= doneAt) return "done";
    if (at === doneAt - 1 || (index === 0 && at === 0)) return "current";
    return "upcoming";
  });
  return (
    <ol className="relative grid grid-cols-4" aria-label="Trip progress">
      <span
        aria-hidden="true"
        className="absolute top-[7px] right-[calc(25%-15px)] left-0 h-px bg-border"
      />
      {STEPS.map((step, index) => (
        <li key={step.label} className="relative flex flex-col items-start gap-2">
          <span
            aria-hidden="true"
            className={cn(
              "flex size-[15px] items-center justify-center rounded-full transition-[background-color,box-shadow] duration-500",
              states[index] === "done" && "bg-foreground text-background",
              states[index] === "current" && "bg-brand ring-4 ring-brand/20",
              states[index] === "upcoming" && "border-2 border-input bg-background",
            )}
          >
            {states[index] === "done" && <CheckIcon className="size-2.5" strokeWidth={3.5} />}
          </span>
          <span
            className={cn(
              "text-sm",
              states[index] === "upcoming"
                ? "text-muted-foreground"
                : "font-medium text-foreground",
            )}
          >
            {step.label}
            <span className="sr-only"> ({states[index]})</span>
          </span>
        </li>
      ))}
    </ol>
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

const LEG_STATUS: Record<string, { label: string; tone: string }> = {
  proposed: { label: "Proposed", tone: "bg-secondary text-secondary-foreground" },
  held: { label: "Held", tone: "bg-brand-soft text-brand-ink" },
  needs_consent: { label: "Needs approval", tone: "bg-warning/12 text-warning" },
  booked: { label: "Booked", tone: "bg-success/12 text-success" },
  submitted: { label: "Submitted", tone: "bg-brand-soft text-brand-ink" },
  planned: { label: "Planned", tone: "bg-secondary text-muted-foreground" },
  scheduled: { label: "Driver set", tone: "bg-success/12 text-success" },
  rescheduled: { label: "Re-timed", tone: "bg-warning/12 text-warning" },
  later: { label: "Opens later", tone: "bg-secondary text-muted-foreground" },
  cancelled: { label: "Cancelled", tone: "bg-destructive/10 text-destructive" },
};

function shortDate(iso: string | null) {
  if (!iso) return "";
  const day = new Date(`${iso}T00:00:00`);
  return day.toLocaleDateString("en-GB", { weekday: "short", day: "numeric", month: "short" });
}

function LegRow({ leg }: { leg: Leg }) {
  const service = SERVICES[leg.source];
  const status = LEG_STATUS[leg.status] ?? { label: leg.status, tone: "bg-secondary" };
  const adapted = leg.note && (leg.source === "railways" || leg.source === "wildlife");
  return (
    <li className="flex gap-3">
      <span className="tabular w-11 shrink-0 pt-1.5 text-right text-xs font-medium text-muted-foreground">
        {leg.time ?? ""}
      </span>
      <ServiceNode source={leg.source} />
      <div className="min-w-0 flex-1 pt-0.5">
        <div className="flex items-start justify-between gap-2">
          <p className="text-[15px] leading-snug font-medium text-foreground">{leg.title}</p>
          <span
            className={cn(
              "inline-flex h-5 shrink-0 items-center rounded-full px-2 text-[11px] font-medium",
              status.tone,
            )}
          >
            {status.label}
          </span>
        </div>
        <p className="mt-0.5 text-sm leading-relaxed text-muted-foreground">
          <span className={cn("font-medium", service.text)}>{service.label}</span> · {leg.detail}
          {leg.price_lkr > 0 && (
            <span className="tabular whitespace-nowrap"> · {formatLkr(leg.price_lkr)}</span>
          )}
        </p>
        {leg.reference && leg.status === "booked" && (
          <p className="tabular mt-1 font-mono text-xs text-foreground">{leg.reference}</p>
        )}
        {leg.note &&
          (adapted && leg.status !== "later" ? (
            <p className="mt-2 flex gap-2 rounded-lg border border-warning/25 bg-warning/8 px-2.5 py-2 text-xs leading-relaxed text-warning">
              <TriangleAlertIcon className="mt-px size-3.5 shrink-0" aria-hidden="true" />
              <span>
                <span className="font-semibold">Adjusted · </span>
                {leg.note}
              </span>
            </p>
          ) : (
            <p className="mt-1.5 flex items-start gap-1.5 text-xs leading-relaxed text-muted-foreground">
              {leg.source === "fleet" && leg.status === "planned" ? (
                <BotIcon className="mt-px size-3.5 shrink-0 text-brand-ink" aria-hidden="true" />
              ) : (
                <ClockIcon className="mt-px size-3.5 shrink-0" aria-hidden="true" />
              )}
              {leg.ride_id ? (
                <Link to={`/fleet/rides/${leg.ride_id}`} className="underline underline-offset-4">
                  {leg.note}
                </Link>
              ) : (
                leg.note
              )}
            </p>
          ))}
      </div>
    </li>
  );
}

function DayCard({ day }: { day: TripDay }) {
  return (
    <li className="flex animate-rise flex-col gap-3 rounded-2xl border border-border/70 bg-card/60 p-4">
      <div className="flex items-baseline justify-between gap-3">
        <div className="min-w-0">
          <p className="text-xs font-medium tracking-wide text-brand-ink uppercase">
            {day.day === 0 ? "Before you fly" : `Day ${day.day} · ${shortDate(day.date)}`}
          </p>
          <h3 className="text-base font-semibold tracking-tight">{day.title}</h3>
        </div>
      </div>
      {day.legs.length > 0 ? (
        <ol className="flex flex-col gap-3.5">
          {day.legs.map((leg) => (
            <LegRow key={leg.leg_id} leg={leg} />
          ))}
        </ol>
      ) : (
        <p className="text-sm text-muted-foreground">Nothing booked: a day to explore.</p>
      )}
      {day.sleep && (
        <p className="flex items-center gap-1.5 border-t border-border/60 pt-2.5 text-xs text-muted-foreground">
          <MoonIcon className="size-3.5" aria-hidden="true" />
          Night at {day.sleep}
        </p>
      )}
    </li>
  );
}

function JobRow({ job }: { job: AgentJob }) {
  const icon =
    job.state === "running" ? (
      <Loader2Icon className="size-4 animate-spin text-brand-ink" aria-hidden="true" />
    ) : job.state === "waiting" ? (
      <ClockIcon className="size-4 text-warning" aria-hidden="true" />
    ) : job.state === "done" ? (
      <CircleCheckIcon className="size-4 text-success" aria-hidden="true" />
    ) : (
      <CircleAlertIcon className="size-4 text-destructive" aria-hidden="true" />
    );
  return (
    <li className="flex gap-3 rounded-xl border border-border bg-card p-3.5">
      <span className="mt-0.5">{icon}</span>
      <div className="min-w-0 flex-1">
        <p className="text-sm font-medium text-foreground">{job.label}</p>
        {job.detail && (
          <p className="mt-0.5 text-sm leading-relaxed text-muted-foreground">{job.detail}</p>
        )}
        {job.steps.length > 0 && (job.state === "running" || job.kind === "booking") && (
          <ol className="mt-2 flex flex-col gap-1 text-xs text-muted-foreground">
            {job.steps.map((step) => (
              <li key={step} className="flex items-center gap-1.5">
                <CheckIcon className="size-3 text-success" aria-hidden="true" />
                {step}
              </li>
            ))}
          </ol>
        )}
      </div>
    </li>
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
                <span className="truncate">{traveller.name ?? "Traveller"}</span>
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

function EmptyJourney() {
  const preview: Service[] = ["hotel", "railways", "wildlife", "fleet", "immigration"];
  const copy: Record<Service, string> = {
    hotel: "Cinnamon hotels in Colombo, Kandy, Yala and Beruwala",
    railways: "Hill-country trains, read live from CeylonGate",
    wildlife: "Yala safari permits, around any closed block",
    fleet: "Cinnamon drivers between every stop",
    immigration: "ETA applications for every traveller",
  };
  return (
    <div className="flex flex-col gap-4">
      <p className="text-sm leading-relaxed text-muted-foreground">
        Answer a few questions and your day-by-day plan builds here.
      </p>
      <ol className="flex flex-col gap-3" aria-label="What the concierge can arrange">
        {preview.map((source) => (
          <li key={source} className="flex items-center gap-3 opacity-85">
            <ServiceNode source={source} />
            <span className="text-sm text-muted-foreground">{copy[source]}</span>
          </li>
        ))}
      </ol>
    </div>
  );
}

function ActionCard({
  trip,
  consentHref,
  onHold,
  isHolding,
  onCompleteBookings,
  isExecuting,
}: {
  trip: TripStateResponse;
  consentHref: string | null;
  onHold: () => void;
  isHolding: boolean;
  onCompleteBookings: () => void;
  isExecuting: boolean;
}) {
  const total = trip.estimate?.total_lkr ?? 0;
  if (trip.stage === "proposed") {
    return (
      <section className="flex flex-col gap-3 rounded-2xl border border-brand/40 bg-brand-soft p-4">
        <div className="flex items-baseline justify-between gap-2">
          <h3 className="text-base font-semibold tracking-tight">Like this plan?</h3>
          {total > 0 && <span className="tabular text-sm font-semibold">≈ {formatLkr(total)}</span>}
        </div>
        <p className="text-sm leading-relaxed text-muted-foreground">
          I'll hold the rooms and ask CeylonGate for your approval of the trains, safari and ETAs.
          Nothing is booked until you approve.
        </p>
        <Button type="button" disabled={isHolding} onClick={onHold} className="h-11 rounded-xl">
          {isHolding && <Loader2Icon className="animate-spin" aria-hidden="true" />}
          Hold this trip
        </Button>
      </section>
    );
  }
  if (trip.stage === "awaiting_consent") {
    const pending = trip.consent?.status !== "approved";
    return (
      <section className="flex flex-col gap-3 rounded-2xl border border-brand bg-brand-soft p-4">
        <div className="flex items-start justify-between gap-3">
          <h3 className="text-base font-semibold tracking-tight">Approve on CeylonGate</h3>
          {trip.consent && (
            <span
              className={cn(
                "inline-flex h-6 shrink-0 items-center rounded-full px-2.5 text-xs font-medium capitalize",
                pending ? "bg-warning/12 text-warning" : "bg-success/12 text-success",
              )}
            >
              {trip.consent.status}
            </span>
          )}
        </div>
        <p className="text-sm leading-relaxed text-muted-foreground">
          Rooms are held. Approve the government items, then complete the bookings. Your passport
          details stay with CeylonGate.
        </p>
        {consentHref && pending && (
          <a
            href={consentHref}
            target="_blank"
            rel="noreferrer"
            className={buttonVariants({ className: "h-11 rounded-xl" })}
          >
            Review and approve
            <ExternalLinkIcon aria-hidden="true" />
          </a>
        )}
        <Button
          type="button"
          variant={pending ? "outline" : "default"}
          disabled={isExecuting}
          onClick={onCompleteBookings}
          className="h-11 rounded-xl"
        >
          {isExecuting && <Loader2Icon className="animate-spin" aria-hidden="true" />}
          {pending ? "I've approved, complete bookings" : "Complete bookings"}
        </Button>
      </section>
    );
  }
  if (trip.stage === "booking") {
    return (
      <section className="flex items-center gap-3 rounded-2xl border border-brand/40 bg-brand-soft p-4 text-sm">
        <Loader2Icon className="size-5 shrink-0 animate-spin text-brand-ink" aria-hidden="true" />
        <span>
          <span className="font-semibold">Booking in the background.</span> Keep chatting; I'll post
          in the chat when it's done.
        </span>
      </section>
    );
  }
  if (trip.stage === "booked") {
    return (
      <section className="flex items-center gap-3 rounded-2xl border border-success/30 bg-success/8 p-4 text-sm">
        <CircleCheckIcon className="size-5 shrink-0 text-success" aria-hidden="true" />
        <span>
          <span className="font-semibold">Your trip is booked.</span> The agents keep watching
          trains, parks and your ETA and post any news in the chat.
        </span>
      </section>
    );
  }
  return null;
}

export function JourneyPanel({
  trip,
  consentHref,
  onHold,
  isHolding,
  onCompleteBookings,
  isExecuting,
  onRequestRefund,
  isRequestingRefund,
}: {
  trip: TripStateResponse | null;
  consentHref: string | null;
  onHold: () => void;
  isHolding: boolean;
  onCompleteBookings: () => void;
  isExecuting: boolean;
  onRequestRefund: (reference: string) => void;
  isRequestingRefund: boolean;
}) {
  const brief = trip?.brief;
  const jobs = trip?.jobs ?? [];
  const estimate = trip?.estimate;
  const govBookings =
    trip?.bookings.filter((booking) => booking.source !== "fleet" && booking.source !== "hotel") ??
    [];

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-col gap-4">
        <div className="flex flex-col gap-1">
          <h2 className="text-2xl font-semibold tracking-tight">Your journey</h2>
          {brief?.arrival_date && brief.days ? (
            <p className="text-sm text-muted-foreground">
              {shortDate(brief.arrival_date)} to {shortDate(brief.departure_date)} · {brief.days}{" "}
              days · {brief.pax ?? "?"} {brief.pax === 1 ? "guest" : "guests"} · {brief.pace}
            </p>
          ) : null}
        </div>
        <Stepper stage={trip?.stage ?? "gather"} />
      </div>

      {trip && (
        <ActionCard
          trip={trip}
          consentHref={consentHref}
          onHold={onHold}
          isHolding={isHolding}
          onCompleteBookings={onCompleteBookings}
          isExecuting={isExecuting}
        />
      )}

      {jobs.length > 0 && (
        <section aria-labelledby="agents-heading" className="flex flex-col gap-3">
          <SectionTitle id="agents-heading" hint="Runs while you're away">
            Agents at work
          </SectionTitle>
          <ul className="flex flex-col gap-2">
            {jobs.map((job) => (
              <JobRow key={job.job_id} job={job} />
            ))}
          </ul>
        </section>
      )}

      {trip && trip.itinerary.length > 0 ? (
        <section aria-labelledby="days-heading" className="flex flex-col gap-3">
          <SectionTitle id="days-heading" hint="Live availability">
            Day by day
          </SectionTitle>
          <ol className="flex flex-col gap-3">
            {trip.itinerary.map((day) => (
              <DayCard key={day.day} day={day} />
            ))}
          </ol>
        </section>
      ) : (
        <EmptyJourney />
      )}

      {estimate && estimate.total_lkr > 0 && (
        <section aria-labelledby="estimate-heading" className="flex flex-col gap-2">
          <SectionTitle id="estimate-heading" hint="Estimate">
            What it costs
          </SectionTitle>
          <dl className="tabular grid grid-cols-[1fr_auto] gap-x-4 gap-y-1.5 rounded-2xl border border-border bg-card p-4 text-sm">
            <dt className="text-muted-foreground">Cinnamon hotels</dt>
            <dd>{formatLkr(estimate.hotel_lkr)}</dd>
            <dt className="text-muted-foreground">Cinnamon drivers</dt>
            <dd>{formatLkr(estimate.fleet_lkr)}</dd>
            <dt className="text-muted-foreground">Trains and park fees (CeylonGate)</dt>
            <dd>{formatLkr(estimate.government_lkr)}</dd>
            <dt className="border-t border-border pt-1.5 font-semibold">Total</dt>
            <dd className="border-t border-border pt-1.5 font-semibold">
              {formatLkr(estimate.total_lkr)}
            </dd>
          </dl>
        </section>
      )}

      {trip && (govBookings.length > 0 || trip.tasks.length > 0) && (
        <section aria-labelledby="bookings-heading" className="flex flex-col gap-3">
          <SectionTitle id="bookings-heading" hint="Live from CeylonGate">
            Government bookings & ETAs
          </SectionTitle>
          {trip.bookings
            .filter((booking) => booking.source !== "fleet" && booking.source !== "hotel")
            .map((booking) => {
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
                      <span className={cn("text-xs font-medium", service.text)}>
                        {service.label}
                      </span>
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

      {trip?.tool_trace && trip.tool_trace.length > 0 && (
        <section aria-labelledby="trace-heading" className="flex flex-col gap-2">
          <SectionTitle id="trace-heading" hint="MCP · A2A · ADK">
            Behind the scenes
          </SectionTitle>
          <ProtocolTrace steps={trip.tool_trace.slice(-18)} />
        </section>
      )}
    </div>
  );
}

function SectionTitle({
  id,
  children,
  hint,
}: {
  id: string;
  children: React.ReactNode;
  hint?: string;
}) {
  return (
    <div className="flex items-baseline justify-between gap-2">
      <h3 id={id} className="text-base font-semibold tracking-tight">
        {children}
      </h3>
      {hint && <span className="text-xs text-muted-foreground">{hint}</span>}
    </div>
  );
}
