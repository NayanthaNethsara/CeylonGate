import { useState } from "react";
import { ChoiceToggle } from "@/components/choice-toggle";
import { GovHeader, PortalShell, SANDBOX_NOTICE } from "@/components/portal-layout";
import { PageHeader, StepIndex } from "@/components/typography";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import {
  Item,
  ItemContent,
  ItemDescription,
  ItemGroup,
  ItemMedia,
  ItemTitle,
} from "@/components/ui/item";
import { padIndex } from "@/lib/format";

type Answer = "pending" | "allowed" | "declined";

const languages = [
  { value: "en", label: "English" },
  { value: "de", label: "Deutsch" },
  { value: "si", label: "සිංහල", lang: "si" },
  { value: "ta", label: "தமிழ்", lang: "ta" },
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
          <span className="text-xs text-foreground">Signed in as Anna Müller</span>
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
          <span>Shown inside the hotel's website, served from the government domain.</span>
          <span>{SANDBOX_NOTICE}</span>
        </>
      }
    >
      <main className="mx-auto flex w-full max-w-5xl flex-1 flex-col gap-6 px-4 py-10 sm:px-6">
        <PageHeader
          eyebrow="Request from Cinnamon Life Concierge · approved partner since 2 Dec 2026"
          title="Cinnamon Life asks to do three things for you"
          description="Only these, only for this trip, for the next 30 minutes."
        />

        <div className="grid gap-4 lg:grid-cols-[1fr_320px]">
          <Card>
            <CardHeader>
              <CardTitle>What you are allowing</CardTitle>
            </CardHeader>
            <CardContent>
              <ItemGroup>
                {requestedItems.map((item, index) => (
                  <Item key={item.title} variant="outline">
                    <ItemMedia>
                      <StepIndex>{padIndex(index)}</StepIndex>
                    </ItemMedia>
                    <ItemContent>
                      <ItemTitle className="text-sm">{item.title}</ItemTitle>
                      <ItemDescription className="text-foreground">{item.detail}</ItemDescription>
                      <ItemDescription>{item.owner}</ItemDescription>
                    </ItemContent>
                  </Item>
                ))}
              </ItemGroup>
            </CardContent>
            <CardFooter className="gap-2">
              {answer === "pending" ? (
                <>
                  <Button size="lg" onClick={() => setAnswer("allowed")}>
                    Allow these three
                  </Button>
                  <Button size="lg" variant="outline" onClick={() => setAnswer("declined")}>
                    Decline
                  </Button>
                </>
              ) : (
                <Alert>
                  <AlertTitle>{answer === "allowed" ? "Allowed" : "Declined"}</AlertTitle>
                  <AlertDescription>
                    {answer === "allowed"
                      ? "Cinnamon Life can do these three things until 14:31. You can withdraw any time."
                      : "Nothing was shared with Cinnamon Life."}
                  </AlertDescription>
                </Alert>
              )}
            </CardFooter>
          </Card>

          <div className="flex flex-col gap-4">
            {disclosures.map((item) => (
              <Card key={item.heading} size="sm">
                <CardHeader>
                  <CardTitle>{item.heading}</CardTitle>
                  <CardDescription>{item.text}</CardDescription>
                </CardHeader>
              </Card>
            ))}
          </div>
        </div>
      </main>
    </PortalShell>
  );
}
