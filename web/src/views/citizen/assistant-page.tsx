import { useState, type FormEvent } from "react";
import { useNavigate } from "react-router";
import { MicIcon, Volume2Icon } from "lucide-react";
import { SANDBOX_NOTICE } from "@/components/portal-layout";
import { Eyebrow, StepIndex, Tag } from "@/components/typography";
import { Button } from "@/components/ui/button";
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

export function AssistantPage() {
  const navigate = useNavigate();
  const [listening, setListening] = useState(false);
  const [readingAloud, setReadingAloud] = useState(true);
  const [draft, setDraft] = useState("");

  function send(event: FormEvent) {
    event.preventDefault();
    setDraft("");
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
      <main className="mx-auto flex w-full max-w-[1440px] flex-1 flex-wrap">
        <section
          aria-label="Conversation"
          className="flex min-w-0 flex-[3_1_560px] flex-col gap-7 border-b px-4 py-8 sm:px-12 lg:border-r lg:border-b-0"
        >
          <div className="flex max-w-[760px] flex-col gap-2">
            <Eyebrow>ඔබ කීවේ · You said (voice)</Eyebrow>
            <p className="text-xl leading-relaxed text-foreground">
              "ලබන සෙනසුරාදා අපි හතර දෙනා දුම්රියෙන් ඇල්ලට යන්න ඕනේ. ඉරිදා යාල බලන්නත් ඕනේ."
            </p>
            <p lang="en" className="text-sm text-muted-foreground">
              "Next Saturday the four of us want to go to Ella by train. On Sunday we also want to
              see Yala."
            </p>
          </div>

          <div className="flex max-w-[760px] flex-col gap-2.5 border-l-2 border-primary pl-4">
            <Eyebrow className="text-primary">සහායක · Assistant</Eyebrow>
            <p className="text-lg leading-[1.7] text-foreground">
              සෙනසුරාදා උදේ 08:45 දුම්රියේ ඔබ හතර දෙනාට ආසන තියෙනවා. යාල 1 කලාපය දෙසැම්බර් 4–6 ගංවතුර නිසා
              වසා ඇති නිසා, ඉරිදා උදේ 5 කලාපය තෝරා ගත්තා. සැලැස්ම දකුණු පැත්තේ තියෙනවා. හරි නම් "ඔව්" කියන්න.
            </p>
            <p lang="en" className="text-sm leading-relaxed text-muted-foreground">
              There are seats for four on the 08:45 on Saturday. Yala Block 1 is closed 4–6 Dec
              because of flooding, so I chose Block 5 on Sunday morning. The plan is on the right.
              Say "yes" if it is right.
            </p>
            <div lang="en" className="flex items-center gap-2.5 text-sm font-medium text-primary">
              <Volume2Icon className="size-4.5" aria-hidden="true" />
              {readingAloud ? (
                <>
                  Reading aloud in Sinhala ·
                  <Button
                    variant="link"
                    className="underline"
                    onClick={() => setReadingAloud(false)}
                  >
                    Stop
                  </Button>
                </>
              ) : (
                <Button variant="link" className="underline" onClick={() => setReadingAloud(true)}>
                  Read aloud again
                </Button>
              )}
            </div>
          </div>

          <form onSubmit={send} className="mt-auto flex flex-wrap items-center gap-5 border-t pt-6">
            <Button
              type="button"
              size="icon-lg"
              aria-label={listening ? "Stop listening" : "Tap and speak"}
              aria-pressed={listening}
              onClick={() => setListening(!listening)}
              className={cn(listening && "bg-destructive hover:bg-destructive")}
            >
              <MicIcon strokeWidth={1.6} />
            </Button>
            <div className="flex min-w-[260px] flex-1 flex-col gap-1.5">
              <label htmlFor="ask" className="text-sm font-semibold text-foreground">
                {listening ? "අහගෙන ඉන්නවා…" : "කතා කරන්න, නැත්නම් ලියන්න"}
              </label>
              <div className="flex border border-input focus-within:border-ring">
                <input
                  id="ask"
                  value={draft}
                  onChange={(event) => setDraft(event.target.value)}
                  placeholder="උදා: ඉරිදා හවස් වෙලාවට වෙනස් කරන්න"
                  className="min-h-13 min-w-0 flex-1 bg-transparent px-3.5 text-base text-foreground outline-none placeholder:text-muted-foreground"
                />
                <button
                  type="submit"
                  className="min-w-24 border-l border-input text-[15px] text-foreground hover:bg-muted"
                >
                  යවන්න
                </button>
              </div>
            </div>
          </form>
        </section>

        <aside
          aria-label="Your plan"
          className="flex min-w-0 flex-[2_1_380px] flex-col gap-5.5 px-4 py-8 sm:px-10"
        >
          <div className="flex flex-col gap-1">
            <Eyebrow>ඔබේ සැලැස්ම · Your plan</Eyebrow>
            <h1 className="text-[26px] font-semibold">ඇල්ල සහ යාල · 5–6 දෙසැම්බර්</h1>
          </div>

          <div className="flex flex-col gap-1.5 border-y py-3">
            <Tag tone="problem">වෙනස් කළා · Changed</Tag>
            <p className="text-base leading-relaxed text-foreground">
              යාල 1 කලාපය වසා ඇත. 5 කලාපය තෝරා ගත්තා.
            </p>
          </div>

          <ol className="flex flex-col">
            {planItems.map((item, index) => (
              <li key={item.title} className="flex gap-3.5 border-b py-3.5">
                <StepIndex className="pt-1">{String(index + 1).padStart(2, "0")}</StepIndex>
                <div className="flex flex-col gap-1">
                  <span className="text-[17px] font-semibold text-foreground">{item.title}</span>
                  <span lang="en" className="text-[15px]">
                    {item.detail}
                  </span>
                  {item.note && (
                    <span lang="en" className="text-[13px] text-muted-foreground">
                      {item.note}
                    </span>
                  )}
                </div>
              </li>
            ))}
          </ol>

          <div className="flex flex-col gap-1">
            <div className="flex items-baseline justify-between">
              <span className="text-base">සේවා ගාස්තුව · Service fee</span>
              <span className="font-heading text-[32px] font-bold tracking-tight text-foreground">
                රු. 0
              </span>
            </div>
            <span lang="en" className="text-[13px] text-muted-foreground">
              Ticket and permit prices are paid at the counter.
            </span>
          </div>

          <div className="mt-auto flex flex-col gap-2">
            <Button className="h-15 text-lg" onClick={() => navigate("/citizen/bookings")}>
              ඔව්, වෙන් කරන්න
            </Button>
            <Button variant="outline" size="lg" className="font-normal">
              යමක් වෙනස් කරන්න
            </Button>
          </div>
        </aside>
      </main>
    </CitizenLayout>
  );
}
