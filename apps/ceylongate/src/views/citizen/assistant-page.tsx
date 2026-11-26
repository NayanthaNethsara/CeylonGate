import { useState, type FormEvent } from "react";
import { useNavigate } from "react-router";
import { MicIcon, SendIcon, Volume2Icon } from "lucide-react";
import { SANDBOX_NOTICE } from "@/components/portal-layout";
import { Eyebrow, Note, StepIndex } from "@/components/typography";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Field, FieldDescription, FieldLabel } from "@/components/ui/field";
import {
  InputGroup,
  InputGroupAddon,
  InputGroupButton,
  InputGroupInput,
} from "@/components/ui/input-group";
import {
  Item,
  ItemContent,
  ItemDescription,
  ItemGroup,
  ItemMedia,
  ItemTitle,
} from "@/components/ui/item";
import type { ProtocolTraceItem } from "@/lib/api";
import { useAccessToken, useCitizenAssist } from "@/lib/queries";
import { padIndex } from "@/lib/format";
import { cn } from "@/lib/utils";
import { CitizenLayout } from "@/views/citizen/citizen-layout";

const planItems = [
  {
    title: "මහනුවර → ඇල්ල දුම්රිය",
    detail: "Sat 5 Dec · 08:45 → 15:10 · 2nd class · 4 seats",
    note: "From seats kept for citizens",
  },
  { title: "යාල 5 කලාපය · සෆාරිය", detail: "Sun 6 Dec · morning · 4 people" },
];

type Turn = { question: string; reply: string; trace: ProtocolTraceItem[] };

export function AssistantPage() {
  const navigate = useNavigate();
  const [listening, setListening] = useState(false);
  const [readingAloud, setReadingAloud] = useState(true);
  const [draft, setDraft] = useState("");
  const [turns, setTurns] = useState<Turn[]>([]);
  const [sessionId, setSessionId] = useState<string>();
  const token = useAccessToken();
  const assist = useCitizenAssist();

  function send(event: FormEvent) {
    event.preventDefault();
    const message = draft.trim();
    if (!message || !token) {
      return;
    }
    assist.mutate(
      { message, session_id: sessionId },
      {
        onSuccess: (reply) => {
          setSessionId(reply.session_id);
          setTurns((previous) => [
            ...previous,
            { question: message, reply: reply.reply, trace: reply.tool_trace ?? [] },
          ]);
          setDraft("");
        },
      },
    );
  }

  return (
    <CitizenLayout
      footer={
        <>
          <span lang="en">Free for citizens. Your voice is not stored.</span>
          <span lang="en">{SANDBOX_NOTICE}</span>
        </>
      }
    >
      <main className="mx-auto grid w-full max-w-7xl flex-1 gap-6 px-4 py-6 sm:px-6 lg:grid-cols-[1fr_400px]">
        <section aria-label="Conversation" className="flex min-w-0 flex-col gap-6">
          <div className="flex max-w-3xl flex-col gap-2">
            <Eyebrow>ඔබ කීවේ · You said (voice)</Eyebrow>
            <p className="text-lg leading-relaxed text-foreground">
              "ලබන සෙනසුරාදා අපි හතර දෙනා දුම්රියෙන් ඇල්ලට යන්න ඕනේ. ඉරිදා යාල බලන්නත් ඕනේ."
            </p>
            <p lang="en" className="text-xs text-muted-foreground">
              "Next Saturday the four of us want to go to Ella by train. On Sunday we also want to
              see Yala."
            </p>
          </div>

          <Card className="max-w-3xl border-l-2 border-l-primary">
            <CardHeader>
              <Eyebrow className="text-primary">සහායක · Assistant</Eyebrow>
            </CardHeader>
            <CardContent className="flex flex-col gap-3">
              <p className="text-base leading-relaxed text-foreground">
                සෙනසුරාදා උදේ 08:45 දුම්රියේ ඔබ හතර දෙනාට ආසන තියෙනවා. යාල 1 කලාපය දෙසැම්බර් 4–6 ගංවතුර නිසා
                වසා ඇති නිසා, ඉරිදා උදේ 5 කලාපය තෝරා ගත්තා. සැලැස්ම දකුණු පැත්තේ තියෙනවා. හරි නම් "ඔව්" කියන්න.
              </p>
              <p lang="en" className="text-xs leading-relaxed text-muted-foreground">
                There are seats for four on the 08:45 on Saturday. Yala Block 1 is closed 4–6 Dec
                because of flooding, so I chose Block 5 on Sunday morning. The plan is on the right.
                Say "yes" if it is right.
              </p>
            </CardContent>
            <CardFooter lang="en" className="gap-2 text-primary">
              <Volume2Icon className="size-4" aria-hidden="true" />
              {readingAloud ? "Reading aloud in Sinhala" : "Finished reading"}
              <Button variant="link" size="sm" onClick={() => setReadingAloud(!readingAloud)}>
                {readingAloud ? "Stop" : "Read aloud again"}
              </Button>
            </CardFooter>
          </Card>

          {turns.map((turn, index) => (
            <div key={index} className="flex max-w-3xl flex-col gap-3">
              <div className="flex flex-col gap-1">
                <Eyebrow>ඔබ කීවේ · You said</Eyebrow>
                <p className="text-base text-foreground">{turn.question}</p>
              </div>
              <Card className="border-l-2 border-l-primary">
                <CardHeader>
                  <Eyebrow className="text-primary">සහායක · Assistant</Eyebrow>
                </CardHeader>
                <CardContent className="flex flex-col gap-3">
                  <p className="text-sm leading-relaxed whitespace-pre-line text-foreground">
                    {turn.reply}
                  </p>
                  {turn.trace.length > 0 && (
                    <div lang="en" className="flex flex-wrap gap-1.5">
                      {turn.trace.map((item, traceIndex) => (
                        <Badge
                          key={`${item.name}-${traceIndex}`}
                          variant={item.status === "error" ? "destructive" : "outline"}
                        >
                          {item.kind === "a2a" ? "A2A" : "MCP"} · {item.name}
                        </Badge>
                      ))}
                    </div>
                  )}
                </CardContent>
              </Card>
            </div>
          ))}

          {assist.error && (
            <Alert variant="destructive" lang="en" className="max-w-3xl">
              <AlertTitle>The assistant could not answer</AlertTitle>
              <AlertDescription>{assist.error.message}</AlertDescription>
            </Alert>
          )}

          <form onSubmit={send} className="mt-auto flex flex-wrap items-end gap-4 border-t pt-6">
            <Button
              type="button"
              aria-label={listening ? "Stop listening" : "Tap and speak"}
              aria-pressed={listening}
              onClick={() => setListening(!listening)}
              className={cn("size-20", listening && "bg-destructive hover:bg-destructive/80")}
            >
              <MicIcon className="size-8" strokeWidth={1.6} />
            </Button>
            <Field className="min-w-60 flex-1">
              <FieldLabel htmlFor="ask">
                {listening ? "අහගෙන ඉන්නවා…" : "කතා කරන්න, නැත්නම් ලියන්න"}
              </FieldLabel>
              <InputGroup className="h-11">
                <InputGroupInput
                  id="ask"
                  value={draft}
                  onChange={(event) => setDraft(event.target.value)}
                  placeholder="උදා: ඉරිදා හවස් වෙලාවට වෙනස් කරන්න"
                  className="text-sm"
                />
                <InputGroupAddon align="inline-end">
                  <InputGroupButton
                    type="submit"
                    variant="secondary"
                    disabled={!token || assist.isPending}
                  >
                    <SendIcon aria-hidden="true" />
                    යවන්න
                  </InputGroupButton>
                </InputGroupAddon>
              </InputGroup>
              {!token && (
                <FieldDescription lang="en">
                  Demo mode: sign in with your NIC to ask the live assistant.
                </FieldDescription>
              )}
              {assist.isPending && (
                <FieldDescription lang="en">
                  The assistant is checking live services…
                </FieldDescription>
              )}
            </Field>
          </form>
        </section>

        <Card aria-label="Your plan">
          <CardHeader>
            <CardDescription>ඔබේ සැලැස්ම · Your plan</CardDescription>
            <CardTitle className="text-lg">ඇල්ල සහ යාල · 5–6 දෙසැම්බර්</CardTitle>
          </CardHeader>
          <CardContent className="flex flex-col gap-4">
            <Alert variant="destructive">
              <AlertTitle>වෙනස් කළා · Changed</AlertTitle>
              <AlertDescription>යාල 1 කලාපය වසා ඇත. 5 කලාපය තෝරා ගත්තා.</AlertDescription>
            </Alert>

            <ItemGroup>
              {planItems.map((item, index) => (
                <Item key={item.title} variant="outline">
                  <ItemMedia>
                    <StepIndex>{padIndex(index)}</StepIndex>
                  </ItemMedia>
                  <ItemContent>
                    <ItemTitle className="text-sm">{item.title}</ItemTitle>
                    <ItemDescription lang="en">{item.detail}</ItemDescription>
                    {item.note && (
                      <ItemDescription lang="en" className="text-primary">
                        {item.note}
                      </ItemDescription>
                    )}
                  </ItemContent>
                </Item>
              ))}
            </ItemGroup>

            <div className="flex items-baseline justify-between border-t pt-4">
              <span className="text-sm">සේවා ගාස්තුව · Service fee</span>
              <span className="text-3xl font-bold tracking-tight text-foreground">රු. 0</span>
            </div>
            <Note lang="en">Ticket and permit prices are paid at the counter.</Note>
          </CardContent>
          <CardFooter className="mt-auto flex-col gap-2">
            <Button
              size="lg"
              className="h-12 w-full text-sm"
              onClick={() => navigate("/citizen/bookings")}
            >
              ඔව්, වෙන් කරන්න
            </Button>
            <Button size="lg" variant="outline" className="w-full">
              යමක් වෙනස් කරන්න
            </Button>
          </CardFooter>
        </Card>
      </main>
    </CitizenLayout>
  );
}
