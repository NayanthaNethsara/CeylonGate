import { useState } from "react";
import { GovHeader, PortalShell, SANDBOX_NOTICE } from "@/components/portal-layout";
import { Eyebrow, StepIndex } from "@/components/typography";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

type Answer = "pending" | "allowed" | "declined";

const languages = [
  { value: "en", label: "English" },
  { value: "de", label: "Deutsch" },
  { value: "si", label: "සිංහල" },
  { value: "ta", label: "தமிழ்" },
];

const requestedItems = [
  {
    title: "Book 3 train seats",
    detail: "Kandy → Ella · Sat 5 Dec · 08:45 · 1st class",
    owner: "Sri Lanka Railways",
  },
  {
    title: "Book a Yala safari permit",
    detail: "Block 5 · Sun 6 Dec · morning · 3 people",
    owner: "Department of Wildlife Conservation",
  },
  {
    title: "Apply for travel authorisation (ETA)",
    detail: "Anna, Jonas and Lena Müller · arriving 3 Dec, leaving 10 Dec",
    owner: "Department of Immigration and Emigration · an officer may review it",
  },
];

const disclosures = [
  {
    heading: "Cinnamon Life will receive",
    text: "Booking numbers, the permit number and the ETA outcome.",
  },
  {
    heading: "Stays with the government",
    text: "Your passport details, travel history and any officer notes.",
  },
  {
    heading: "You can stop this",
    text: "Withdraw at any time. Every use is recorded and you can see it.",
  },
];

export function ConsentPage() {
  const [language, setLanguage] = useState("en");
  const [answer, setAnswer] = useState<Answer>("pending");

  return (
    <PortalShell
      header={
        <GovHeader
          subtitle={
            <span className="text-xs text-muted-foreground">
              CeylonGate consent · this page is run by the government, not the hotel
            </span>
          }
        >
          <span className="text-sm text-foreground">Signed in as Anna Müller</span>
          <nav aria-label="Language" className="flex flex-wrap items-center text-sm">
            {languages.map((item, index) => (
              <span key={item.value} className="flex items-center">
                {index > 0 && <span className="px-1.5 text-muted-foreground">·</span>}
                <button
                  type="button"
                  lang={item.value}
                  aria-pressed={language === item.value}
                  onClick={() => setLanguage(item.value)}
                  className={cn(
                    "min-h-10",
                    language === item.value
                      ? "font-semibold text-foreground"
                      : "text-primary hover:text-primary-hover",
                  )}
                >
                  {item.label}
                </button>
              </span>
            ))}
          </nav>
        </GovHeader>
      }
      footer={
        <>
          <span>Shown inside the hotel's website, served from the government domain.</span>
          <span>{SANDBOX_NOTICE}</span>
        </>
      }
    >
      <main className="mx-auto flex w-full max-w-[1120px] flex-1 flex-col gap-8 px-4 py-12 sm:px-10">
        <div className="flex flex-col gap-2 border-b pb-5">
          <Eyebrow>
            Request from Cinnamon Life Concierge · approved partner since 2 Dec 2026
          </Eyebrow>
          <h1 className="font-heading text-[28px] leading-tight font-semibold tracking-tight sm:text-[34px]">
            Cinnamon Life asks to do three things for you
          </h1>
          <p className="text-[17px] font-medium">
            Only these, only for this trip, for the next 30 minutes.
          </p>
        </div>

        <div className="flex flex-wrap gap-12">
          <ol className="flex min-w-0 flex-[3_1_460px] flex-col border-t">
            {requestedItems.map((item, index) => (
              <li key={item.title} className="flex gap-4.5 border-b py-4.5">
                <StepIndex className="pt-0.5">{String(index + 1).padStart(2, "0")}</StepIndex>
                <div className="flex flex-col gap-1">
                  <span className="text-lg font-semibold text-foreground">{item.title}</span>
                  <span className="text-[15px]">{item.detail}</span>
                  <span className="text-[13px] text-muted-foreground">{item.owner}</span>
                </div>
              </li>
            ))}
          </ol>

          <aside className="flex min-w-0 flex-[2_1_320px] flex-col gap-5.5">
            {disclosures.map((item) => (
              <div key={item.heading} className="flex flex-col gap-1.5">
                <Eyebrow>{item.heading}</Eyebrow>
                <p className="text-[15px] leading-relaxed">{item.text}</p>
              </div>
            ))}
          </aside>
        </div>

        {answer === "pending" ? (
          <div className="flex flex-wrap gap-3 pt-2">
            <Button size="lg" onClick={() => setAnswer("allowed")}>
              Allow these three
            </Button>
            <Button size="lg" variant="outline" onClick={() => setAnswer("declined")}>
              Decline
            </Button>
          </div>
        ) : (
          <p
            role="status"
            className={cn(
              "pt-2 text-base font-semibold",
              answer === "allowed" ? "text-primary" : "text-foreground",
            )}
          >
            {answer === "allowed"
              ? "Allowed. Cinnamon Life can do these three things until 14:31. You can withdraw any time."
              : "Declined. Nothing was shared with Cinnamon Life."}
          </p>
        )}
      </main>
    </PortalShell>
  );
}
