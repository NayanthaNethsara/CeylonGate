import { useState, type ComponentProps, type FormEvent } from "react";
import { useNavigate } from "react-router";
import { GovernmentLine } from "@/components/brand";
import { GovHeader, PortalShell } from "@/components/portal-layout";
import { Eyebrow, StepIndex } from "@/components/typography";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { cn } from "@/lib/utils";

type Audience = "citizen" | "staff" | "partner";

const audiences: { value: Audience; label: string; sublabel: string; lang?: string }[] = [
  { value: "citizen", label: "Citizen", sublabel: "පුරවැසි", lang: "si" },
  { value: "staff", label: "Government staff", sublabel: "රාජ්‍ය නිලධාරී", lang: "si" },
  { value: "partner", label: "Partner business", sublabel: "Approved companies" },
];

const destinations: Record<Audience, string> = {
  citizen: "/citizen",
  staff: "/staff",
  partner: "/partner",
};

const languages = [
  { value: "si", label: "සිංහල" },
  { value: "ta", label: "தமிழ்" },
  { value: "en", label: "English" },
];

const promises = [
  "Free for citizens",
  "Nothing shared without your consent",
  "Every action recorded",
];

function Field({ id, label, ...props }: { id: string; label: string } & ComponentProps<"input">) {
  return (
    <div className="flex flex-col gap-1.5">
      <Label htmlFor={id}>{label}</Label>
      <Input id={id} {...props} />
    </div>
  );
}

function CitizenFields() {
  return (
    <>
      <Field id="nic" label="NIC number" defaultValue="199034500342" autoComplete="username" />
      <Field
        id="sms"
        label="6-digit code sent to your phone"
        inputMode="numeric"
        defaultValue="771 204"
        className="font-mono tracking-widest"
      />
    </>
  );
}

function StaffFields() {
  return (
    <>
      <Field
        id="officer"
        label="Official email or officer ID"
        defaultValue="k.perera@wildlife.gov.lk"
        autoComplete="username"
      />
      <Field
        id="password"
        label="Password"
        type="password"
        defaultValue="password123"
        autoComplete="current-password"
      />
      <Field
        id="totp"
        label="6-digit code from your authenticator app"
        inputMode="numeric"
        defaultValue="482 910"
        className="font-mono tracking-widest"
      />
    </>
  );
}

function PartnerFields() {
  return (
    <>
      <Field
        id="partner-email"
        label="Work email"
        defaultValue="s.demel@cinnamon.demo"
        autoComplete="username"
      />
      <Field
        id="partner-password"
        label="Password"
        type="password"
        defaultValue="password123"
        autoComplete="current-password"
      />
    </>
  );
}

const formHints: Record<Audience, string> = {
  citizen: "No account needed. We send a code to the phone linked to your NIC.",
  staff: "Staff accounts are created by your department admin",
  partner: "Partner accounts are created when the government approves your business",
};

export function LoginPage() {
  const navigate = useNavigate();
  const [audience, setAudience] = useState<Audience>("staff");
  const [language, setLanguage] = useState("en");

  function signIn(event: FormEvent) {
    event.preventDefault();
    navigate(destinations[audience]);
  }

  return (
    <PortalShell
      header={
        <GovHeader subtitle={<GovernmentLine />}>
          <nav aria-label="Language" className="flex">
            {languages.map((item) => (
              <button
                key={item.value}
                type="button"
                lang={item.value}
                aria-pressed={language === item.value}
                onClick={() => setLanguage(item.value)}
                className={cn(
                  "min-h-10 px-3.5 text-sm",
                  language === item.value
                    ? "border-b-2 border-primary font-semibold text-foreground"
                    : "text-body hover:text-foreground",
                )}
              >
                {item.label}
              </button>
            ))}
          </nav>
        </GovHeader>
      }
      footer={
        <>
          <span>Prototype. Ministry systems are sandboxed.</span>
          <span>Privacy notice · Personal Data Protection Act</span>
        </>
      }
    >
      <main className="mx-auto flex w-full max-w-[1440px] flex-1 flex-wrap">
        <section className="flex min-w-0 flex-[1_1_520px] flex-col justify-between gap-12 border-b px-4 py-12 sm:px-10 lg:border-r lg:border-b-0 lg:px-16 lg:py-18">
          <div className="flex max-w-[560px] flex-col gap-4">
            <Eyebrow>National service gateway</Eyebrow>
            <h1 className="font-heading text-[32px] leading-[1.15] font-semibold tracking-tight sm:text-[44px]">
              Government services, used safely by people and their agents
            </h1>
            <p className="text-lg leading-relaxed font-medium">
              Citizens use services free in Sinhala, Tamil or English. Officers decide what needs a
              person. Approved businesses build on the same services, with your consent.
            </p>
          </div>
          <ol className="grid grid-cols-1 gap-4 sm:grid-cols-3 sm:gap-0">
            {promises.map((promise, index) => (
              <li key={promise} className={cn("sm:px-5 sm:first:pl-0", index > 0 && "sm:border-l")}>
                <StepIndex className="mb-2 block">{String(index + 1).padStart(2, "0")}</StepIndex>
                <span className="text-[15px] text-foreground">{promise}</span>
              </li>
            ))}
          </ol>
        </section>

        <section
          aria-label="Sign in"
          className="flex max-w-[620px] min-w-0 flex-[1_1_440px] flex-col gap-7 px-4 py-12 sm:px-10 lg:px-16 lg:py-18"
        >
          <div className="flex flex-col gap-1.5">
            <h2 className="font-heading text-[26px] font-semibold tracking-tight">Sign in</h2>
            <p className="text-[15px]">Choose who you are.</p>
          </div>

          <div role="tablist" aria-label="Account type" className="grid grid-cols-3">
            {audiences.map((item) => {
              const selected = item.value === audience;
              return (
                <button
                  key={item.value}
                  type="button"
                  role="tab"
                  id={`tab-${item.value}`}
                  aria-selected={selected}
                  aria-controls="sign-in-form"
                  onClick={() => setAudience(item.value)}
                  className={cn(
                    "flex min-h-13 flex-col justify-center px-1 text-left",
                    selected
                      ? "border-b-2 border-primary text-foreground"
                      : "border-b border-border-strong text-body hover:text-foreground",
                  )}
                >
                  <span className="text-[15px] leading-tight font-semibold">{item.label}</span>
                  <span lang={item.lang} className="text-xs text-muted-foreground">
                    {item.sublabel}
                  </span>
                </button>
              );
            })}
          </div>

          <form
            id="sign-in-form"
            role="tabpanel"
            aria-labelledby={`tab-${audience}`}
            onSubmit={signIn}
            className="flex flex-col gap-4.5"
          >
            {audience === "citizen" && <CitizenFields />}
            {audience === "staff" && <StaffFields />}
            {audience === "partner" && <PartnerFields />}
            <Button type="submit" size="lg">
              Sign in
            </Button>
            <div className="flex flex-wrap justify-between gap-2 text-sm">
              <a href="#forgot">Forgot password</a>
              <span className="text-muted-foreground">{formHints[audience]}</span>
            </div>
          </form>

          <div className="flex flex-col gap-2 border-t pt-5">
            <Eyebrow>Other ways in</Eyebrow>
            <p className="text-sm leading-relaxed">
              <strong className="text-foreground">Citizens</strong> sign in with NIC number and a
              code sent to their phone, or ask questions without signing in.
            </p>
            <p className="text-sm leading-relaxed">
              <strong className="text-foreground">Businesses</strong> sign in to the partner portal,
              or <a href="#apply">apply to become a partner</a>.
            </p>
            <p className="text-xs text-muted-foreground">
              Sign-in is handled by the government identity server. Demo uses seeded profiles.
            </p>
          </div>
        </section>
      </main>
    </PortalShell>
  );
}
