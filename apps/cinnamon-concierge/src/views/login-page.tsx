import { useEffect, useId, useState, type FormEvent } from "react";
import {
  ArrowUpRightIcon,
  BedDoubleIcon,
  CarFrontIcon,
  KeyRoundIcon,
  UserRoundIcon,
  Loader2Icon,
  ShieldCheckIcon,
  TrainFrontIcon,
  type LucideIcon,
} from "lucide-react";
import { Navigate, useNavigate, useSearchParams } from "react-router";
import { Wordmark } from "@/components/app-sidebar";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { ApiError } from "@/lib/api";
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

/** The government gateway this demo partner runs on, linked so demo visitors can find it. */
const CEYLONGATE_DEMO_URL = "https://ceylongate.thekade.tech";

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
  const usernameId = useId();
  const passwordId = useId();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    document.title = "Sign in · Cinnamon Life Concierge";
  }, []);

  if (auth) {
    return <Navigate to={next} replace />;
  }

  async function signIn(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await signInDemoGuest(username.trim(), password);
      setPassword("");
      void navigate(next, { replace: true });
    } catch (err) {
      setError(
        err instanceof ApiError && err.status === 401
          ? "Incorrect username or password. Check the tester login you were given."
          : err instanceof Error
            ? err.message
            : "Sign-in failed. Please try again.",
      );
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="login-hero grid min-h-dvh lg:grid-cols-[minmax(0,1.05fr)_minmax(0,1fr)]">
      <section
        aria-label="Cinnamon Life Concierge"
        className="relative hidden overflow-hidden p-10 text-[#fffaf6] lg:flex lg:flex-col lg:justify-between xl:p-14"
      >
        <Wordmark className="text-4xl" />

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
        <div className="glass-card flex w-full max-w-md animate-rise flex-col gap-7 rounded-3xl p-7 text-[#fffaf6] sm:p-9">
          <div className="flex flex-col gap-3">
            <Wordmark className="text-3xl lg:hidden" />
            <h2 className="text-3xl font-bold tracking-[-0.03em] text-[#fffaf6]">Welcome back</h2>
            <p className="text-[15px] leading-relaxed text-[#fffaf6]/75">
              Sign in to plan, hold and book your trip. Your plans and live updates wait here for
              you.
            </p>
            <a
              href={CEYLONGATE_DEMO_URL}
              target="_blank"
              rel="noopener noreferrer"
              className="group inline-flex items-center gap-2 self-start rounded-full bg-white/8 py-1 pr-3 pl-1 text-sm ring-1 ring-white/15 transition-colors hover:bg-white/12 hover:ring-white/30"
            >
              <span className="rounded-full bg-[#fffaf6] px-2 py-0.5 text-xs font-medium text-[#1c1714]">
                Demo gateway
              </span>
              <span className="font-medium text-[#fffaf6]">Open CeylonGate</span>
              <ArrowUpRightIcon
                className="size-3.5 text-[#fffaf6]/70 transition-transform group-hover:translate-x-0.5 group-hover:-translate-y-0.5"
                aria-hidden="true"
              />
            </a>
          </div>

          {error && (
            <Alert variant="destructive" role="alert">
              <AlertDescription>{error}</AlertDescription>
            </Alert>
          )}

          <form className="flex flex-col gap-4" onSubmit={(event) => void signIn(event)}>
            <div className="flex flex-col gap-1.5">
              <label htmlFor={usernameId} className="text-sm font-medium text-[#fffaf6]/90">
                Username
              </label>
              <div className="relative">
                <UserRoundIcon
                  className="pointer-events-none absolute top-1/2 left-3.5 size-4 -translate-y-1/2 text-[#fffaf6]/65"
                  aria-hidden="true"
                />
                <input
                  id={usernameId}
                  type="text"
                  name="username"
                  autoComplete="username"
                  autoCapitalize="none"
                  spellCheck={false}
                  required
                  maxLength={120}
                  value={username}
                  onChange={(event) => setUsername(event.target.value)}
                  className="glass-field h-12 w-full rounded-2xl pr-3 pl-10 text-[15px] outline-none"
                />
              </div>
            </div>
            <div className="flex flex-col gap-1.5">
              <label htmlFor={passwordId} className="text-sm font-medium text-[#fffaf6]/90">
                Password
              </label>
              <div className="relative">
                <KeyRoundIcon
                  className="pointer-events-none absolute top-1/2 left-3.5 size-4 -translate-y-1/2 text-[#fffaf6]/65"
                  aria-hidden="true"
                />
                <input
                  id={passwordId}
                  type="password"
                  name="password"
                  autoComplete="current-password"
                  autoCapitalize="none"
                  spellCheck={false}
                  required
                  maxLength={128}
                  value={password}
                  onChange={(event) => setPassword(event.target.value)}
                  className="glass-field h-12 w-full rounded-2xl pr-3 pl-10 text-[15px] outline-none"
                />
              </div>
            </div>

            <Button
              type="submit"
              size="lg"
              className="h-12 rounded-2xl bg-[#fffaf6] text-[#1c1714] shadow-[0_8px_24px_-8px_rgb(0_0_0/0.5)] hover:bg-white disabled:bg-[#fffaf6]/35 disabled:text-[#fffaf6]/80 disabled:opacity-100"
              disabled={busy || !username.trim() || !password}
            >
              {busy && <Loader2Icon className="animate-spin" aria-hidden="true" />}
              Sign in
            </Button>
            <p className="text-xs leading-relaxed text-[#fffaf6]/65">
              Use the tester login you were given. You plan as the demo guest Anna Müller,
              travelling with Jonas and Lena. The session ends when you close the tab.
            </p>
          </form>

          <p className="flex items-start gap-2.5 rounded-2xl border border-white/10 bg-white/8 px-4 py-3 text-xs leading-relaxed text-[#fffaf6]/75">
            <ShieldCheckIcon className="mt-0.5 size-4 shrink-0 text-[#a8e6b8]" aria-hidden="true" />
            Train seats, safari permits and ETAs are booked only after you approve them on
            CeylonGate. Cinnamon never sees your passport details.
          </p>
        </div>
      </section>
    </main>
  );
}
