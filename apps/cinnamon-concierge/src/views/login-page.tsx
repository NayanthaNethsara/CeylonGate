import { useEffect, useId, useState, type FormEvent } from "react";
import {
  BedDoubleIcon,
  CarFrontIcon,
  KeyRoundIcon,
  Loader2Icon,
  ShieldCheckIcon,
  TrainFrontIcon,
  type LucideIcon,
} from "lucide-react";
import { Navigate, useNavigate, useSearchParams } from "react-router";
import { HorizonMark } from "@/components/app-sidebar";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { ApiError, fetchDemoGuest, type DemoGuest } from "@/lib/api";
import { signInDemoGuest, useStoredAuth } from "@/lib/auth";

const PROMISES: { icon: LucideIcon; title: string; body: string }[] = [
  {
    icon: BedDoubleIcon,
    title: "Four Cinnamon hotels, one plan",
    body: "Colombo, Kandy, Yala and the coast, held for you while you decide.",
  },
  {
    icon: TrainFrontIcon,
    title: "Live trains and Yala permits",
    body: "Seats and safari jeeps read live from CeylonGate, the government gateway.",
  },
  {
    icon: CarFrontIcon,
    title: "Drivers that follow your train",
    body: "Our fleet agent confirms each ride near the day and moves it if a train runs late.",
  },
];

function safeNext(raw: string | null): string {
  return raw && raw.startsWith("/") && !raw.startsWith("//") && !raw.startsWith("/login")
    ? raw
    : "/";
}

export function LoginPage() {
  const auth = useStoredAuth();
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const next = safeNext(params.get("next"));
  const passcodeId = useId();
  const [guest, setGuest] = useState<DemoGuest | null>(null);
  const [passcode, setPasscode] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    document.title = "Sign in · Cinnamon Life Concierge";
    let live = true;
    fetchDemoGuest()
      .then((found) => live && setGuest(found))
      .catch((err: unknown) => {
        if (live) setError(err instanceof Error ? err.message : "The concierge is not reachable.");
      });
    return () => {
      live = false;
    };
  }, []);

  if (auth) {
    return <Navigate to={next} replace />;
  }

  const name = guest?.name ?? "the demo guest";

  async function signIn(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await signInDemoGuest(passcode.trim());
      setPasscode("");
      void navigate(next, { replace: true });
    } catch (err) {
      setError(
        err instanceof ApiError && err.status === 401
          ? "That passcode is not right. Check it and try again."
          : err instanceof Error
            ? err.message
            : "Sign-in failed. Please try again.",
      );
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="grid min-h-dvh bg-sidebar lg:grid-cols-[minmax(0,1.05fr)_minmax(0,1fr)]">
      <section
        aria-label="Cinnamon Life Concierge"
        className="login-hero relative hidden overflow-hidden p-10 text-[#fffaf6] lg:flex lg:flex-col lg:justify-between xl:p-14"
      >
        <div className="flex items-center gap-3">
          <HorizonMark className="size-10" />
          <span className="flex flex-col leading-tight">
            <span className="text-lg font-bold tracking-tight">Cinnamon</span>
            <span className="text-sm text-[#fffaf6]/70">Life Concierge</span>
          </span>
        </div>

        <div className="flex max-w-xl flex-col gap-8">
          <h1 className="text-[clamp(2.4rem,1.4rem+2.6vw,3.6rem)] leading-[1.03] font-bold tracking-[-0.035em] text-[#fffaf6]">
            Tell us your dates. We'll plan Sri Lanka around them.
          </h1>
          <ul className="flex flex-col gap-5">
            {PROMISES.map(({ icon: Icon, title, body }) => (
              <li key={title} className="flex gap-4">
                <span className="flex size-11 shrink-0 items-center justify-center rounded-2xl bg-[#fffaf6]/10 ring-1 ring-[#fffaf6]/15">
                  <Icon className="size-5 text-[#f3c39a]" aria-hidden="true" />
                </span>
                <span className="flex flex-col gap-0.5">
                  <span className="font-semibold">{title}</span>
                  <span className="text-sm leading-relaxed text-[#fffaf6]/70">{body}</span>
                </span>
              </li>
            ))}
          </ul>
        </div>

        <p className="text-xs text-[#fffaf6]/55">
          Demo partner. Government systems are sandboxed and reached only through CeylonGate.
        </p>
      </section>

      <section className="flex items-center justify-center px-5 py-10 sm:px-10">
        <div className="hotel-card flex w-full max-w-md animate-rise flex-col gap-7 rounded-[1.75rem] p-7 sm:p-9">
          <div className="flex flex-col gap-3">
            <HorizonMark className="size-11 lg:hidden" />
            <h2 className="text-3xl font-bold tracking-[-0.03em]">Welcome back</h2>
            <p className="text-[15px] leading-relaxed text-muted-foreground">
              Sign in to plan, hold and book your trip. Your plans and live updates wait here for
              you.
            </p>
          </div>

          {error && (
            <Alert variant="destructive" role="alert">
              <AlertDescription>{error}</AlertDescription>
            </Alert>
          )}

          <form className="flex flex-col gap-4" onSubmit={(event) => void signIn(event)}>
            <div className="flex items-center gap-3 rounded-2xl border border-border/60 bg-background/60 px-4 py-3">
              <span
                aria-hidden="true"
                className="flex size-10 shrink-0 items-center justify-center rounded-full bg-primary/10 text-sm font-semibold text-primary"
              >
                {(guest?.name ?? "G").slice(0, 1)}
              </span>
              <span className="flex min-w-0 flex-col leading-tight">
                <span className="truncate font-semibold">{guest?.name ?? "Demo guest"}</span>
                <span className="truncate text-xs text-muted-foreground">
                  {guest ? `${guest.email} · demo account` : "Loading the demo account…"}
                </span>
              </span>
            </div>

            {guest?.passcode_required && (
              <div className="flex flex-col gap-1.5">
                <label htmlFor={passcodeId} className="text-sm font-medium">
                  Demo passcode
                </label>
                <div className="relative">
                  <KeyRoundIcon
                    className="pointer-events-none absolute top-1/2 left-3.5 size-4 -translate-y-1/2 text-muted-foreground"
                    aria-hidden="true"
                  />
                  <input
                    id={passcodeId}
                    type="password"
                    name="passcode"
                    autoComplete="current-password"
                    required
                    maxLength={128}
                    value={passcode}
                    onChange={(event) => setPasscode(event.target.value)}
                    className="h-12 w-full rounded-xl border border-input bg-background pr-3 pl-10 text-[15px] outline-none focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/40"
                  />
                </div>
              </div>
            )}

            <Button
              type="submit"
              size="lg"
              className="h-12 rounded-xl"
              disabled={busy || !guest || (guest.passcode_required && !passcode.trim())}
            >
              {busy && <Loader2Icon className="animate-spin" aria-hidden="true" />}
              Continue as {name}
            </Button>
            <p className="text-xs leading-relaxed text-muted-foreground">
              This is a demo: everyone signs in as the same guest, travelling with Jonas and Lena
              Müller. Nothing you type here is stored. The session ends when you close the tab.
            </p>
          </form>

          <p className="flex items-start gap-2.5 rounded-2xl bg-secondary/70 px-4 py-3 text-xs leading-relaxed text-muted-foreground">
            <ShieldCheckIcon className="mt-0.5 size-4 shrink-0 text-success" aria-hidden="true" />
            Train seats, safari permits and ETAs are booked only after you approve them on
            CeylonGate. Cinnamon never sees your passport details.
          </p>
        </div>
      </section>
    </main>
  );
}
