import { useState, type FormEvent } from "react";
import { useNavigate, useSearchParams } from "react-router";
import { GovernmentLine } from "@/components/brand";
import { ChoiceToggle } from "@/components/choice-toggle";
import { GovHeader, PortalShell, SANDBOX_NOTICE } from "@/components/portal-layout";
import { Eyebrow, Note, StepIndex } from "@/components/typography";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Field, FieldDescription, FieldGroup, FieldLabel } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { isWso2Configured, sanitizeReturnTo } from "@/lib/auth";
import { NativeSignIn } from "@/views/login/native-sign-in";
import { padIndex } from "@/lib/format";

type Audience = "citizen" | "staff" | "partner";

type LoginField = {
  id: string;
  label: string;
  defaultValue: string;
  type?: string;
  numeric?: boolean;
};

const audiences: {
  value: Audience;
  label: string;
  sublabel: string;
  sublabelLang: string;
  destination: string;
  hint: string;
  fields: LoginField[];
}[] = [
  {
    value: "citizen",
    label: "Citizen",
    sublabel: "පුරවැසි",
    sublabelLang: "si",
    destination: "/citizen",
    hint: "No account needed. We send a code to the phone linked to your NIC.",
    fields: [
      { id: "nic", label: "NIC number", defaultValue: "199034500342" },
      {
        id: "sms",
        label: "6-digit code sent to your phone",
        defaultValue: "771 204",
        numeric: true,
      },
    ],
  },
  {
    value: "staff",
    label: "Government staff",
    sublabel: "රාජ්‍ය නිලධාරී",
    sublabelLang: "si",
    destination: "/staff",
    hint: "Staff accounts are created by your department admin.",
    fields: [
      {
        id: "officer",
        label: "Official email or officer ID",
        defaultValue: "k.perera@wildlife.gov.lk",
      },
      { id: "password", label: "Password", defaultValue: "password123", type: "password" },
      {
        id: "totp",
        label: "6-digit code from your authenticator app",
        defaultValue: "482 910",
        numeric: true,
      },
    ],
  },
  {
    value: "partner",
    label: "Partner business",
    sublabel: "Approved companies",
    sublabelLang: "en",
    destination: "/partner",
    hint: "Partner accounts are created when the government approves your business.",
    fields: [
      { id: "partner-email", label: "Work email", defaultValue: "s.demel@cinnamon.demo" },
      { id: "partner-password", label: "Password", defaultValue: "password123", type: "password" },
    ],
  },
];

const languages = [
  { value: "si", label: "සිංහල", lang: "si" },
  { value: "ta", label: "தமிழ்", lang: "ta" },
  { value: "en", label: "English" },
];

const promises = [
  "Free for citizens",
  "Nothing shared without your consent",
  "Every action recorded",
];

export function LoginPage() {
  const navigate = useNavigate();
  const [audienceValue, setAudienceValue] = useState<Audience>("staff");
  const [language, setLanguage] = useState("en");
  const [searchParams] = useSearchParams();
  const audience = audiences.find((item) => item.value === audienceValue) ?? audiences[1];
  const destination = sanitizeReturnTo(searchParams.get("returnTo"), audience.destination);
  const identityServer = isWso2Configured();

  function signInDemo(event: FormEvent) {
    event.preventDefault();
    navigate(destination);
  }

  return (
    <PortalShell
      header={
        <GovHeader subtitle={<GovernmentLine />}>
          <ChoiceToggle
            label="Language"
            choices={languages}
            value={language}
            onChange={setLanguage}
          />
        </GovHeader>
      }
      footer={
        <>
          <span>{SANDBOX_NOTICE}</span>
          <span>Privacy notice · Personal Data Protection Act</span>
        </>
      }
    >
      <main className="mx-auto grid w-full max-w-7xl flex-1 items-center gap-10 px-4 py-10 sm:px-6 lg:grid-cols-[1fr_440px] lg:py-16">
        <section className="flex flex-col gap-10">
          <div className="flex max-w-xl flex-col gap-4">
            <Eyebrow>National service gateway</Eyebrow>
            <h1 className="text-3xl leading-tight font-semibold tracking-tight sm:text-4xl">
              Government services, used safely by people and their agents
            </h1>
            <p className="text-sm leading-relaxed">
              Citizens use services free in Sinhala, Tamil or English. Officers decide what needs a
              person. Approved businesses build on the same services, with your consent.
            </p>
          </div>
          <ol className="grid gap-3 sm:grid-cols-3">
            {promises.map((promise, index) => (
              <li key={promise} className="flex flex-col gap-1.5 border-t pt-3">
                <StepIndex>{padIndex(index)}</StepIndex>
                <span className="text-sm text-foreground">{promise}</span>
              </li>
            ))}
          </ol>
        </section>

        <Card>
          <CardHeader>
            <CardTitle className="text-base">Sign in</CardTitle>
            <CardDescription>Choose who you are.</CardDescription>
          </CardHeader>
          <CardContent className="flex flex-col gap-5">
            <Tabs
              value={audienceValue}
              onValueChange={(value) => setAudienceValue(value as Audience)}
            >
              <TabsList variant="line" className="h-auto w-full">
                {audiences.map((item) => (
                  <TabsTrigger
                    key={item.value}
                    value={item.value}
                    className="h-auto flex-col items-start py-1.5"
                  >
                    <span>{item.label}</span>
                    <span
                      lang={item.sublabelLang}
                      className="text-[10px] font-normal text-muted-foreground"
                    >
                      {item.sublabel}
                    </span>
                  </TabsTrigger>
                ))}
              </TabsList>
            </Tabs>

            {identityServer ? (
              <NativeSignIn destination={destination} onSignedIn={() => navigate(destination)} />
            ) : (
              <form onSubmit={signInDemo}>
                <FieldGroup>
                  {audience.fields.map((field) => (
                    <Field key={`${audience.value}-${field.id}`}>
                      <FieldLabel htmlFor={field.id}>{field.label}</FieldLabel>
                      <Input
                        id={field.id}
                        type={field.type ?? "text"}
                        inputMode={field.numeric ? "numeric" : undefined}
                        defaultValue={field.defaultValue}
                        className={field.numeric ? "tracking-widest" : undefined}
                      />
                    </Field>
                  ))}
                  <Field>
                    <Button type="submit" size="lg">
                      Sign in
                    </Button>
                    <FieldDescription className="flex flex-wrap justify-between gap-2">
                      <a href="#forgot">Forgot password</a>
                      <span>{audience.hint}</span>
                    </FieldDescription>
                    <FieldDescription>
                      Demo mode: the identity server is not configured, so any values sign you in.
                    </FieldDescription>
                  </Field>
                </FieldGroup>
              </form>
            )}
          </CardContent>
          <CardFooter className="flex-col items-start gap-2 border-t">
            <Eyebrow>Other ways in</Eyebrow>
            <p className="text-xs leading-relaxed">
              <strong className="text-foreground">Citizens</strong> sign in with NIC number and a
              code sent to their phone, or ask questions without signing in.
            </p>
            <p className="text-xs leading-relaxed">
              <strong className="text-foreground">Businesses</strong> sign in to the partner portal,
              or{" "}
              <a href="#apply" className="text-primary underline-offset-4 hover:underline">
                apply to become a partner
              </a>
              .
            </p>
            <Note>
              Sign-in is handled by the government identity server. Demo uses seeded profiles.
            </Note>
          </CardFooter>
        </Card>
      </main>
    </PortalShell>
  );
}
