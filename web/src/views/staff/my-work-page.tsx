import { Link } from "react-router";
import { StatRow } from "@/components/stat-row";
import { Note, PageIntro, Row, SectionHeading, StepIndex } from "@/components/typography";
import { buttonVariants } from "@/components/ui/button";
import { StaffPortal } from "@/views/staff/staff-portal";

const tasks = [
  {
    title: "Group permit: 12 jeeps, Block 5, Sat 12 Dec",
    detail:
      "Hill Country Tours · delegated task · AI suggests approve with a 06:30 start to spread traffic",
    due: "due in 3 h",
    to: "/staff#group-permit",
  },
  {
    title: "Refunds for the Block 1 closure: 6 permit holders declined Block 5",
    detail: "Policy allows full refund · approve all in one step",
    due: "due today",
    to: "/staff#refunds",
  },
  {
    title: "Block 1 closure ends Sat 6 Dec: confirm reopening or extend",
    detail: "Reminder set when you published the closure",
    due: "by 6 Dec",
    to: "/staff/command",
  },
];

const team = [
  { name: "S. Fernando", duty: "Ranger · Block 5 gate" },
  { name: "M. Nawaz", duty: "Permit counter" },
];

export function MyWorkPage() {
  return (
    <StaffPortal role="warden" footer="Prototype. Ministry systems are sandboxed. Demo data.">
      <PageIntro
        eyebrow="Department of Wildlife Conservation · Yala office · Wed 2 Dec"
        title="Good morning. Three things need you today."
      />

      <StatRow
        stats={[
          { value: "3", label: "Tasks waiting for you" },
          { value: "214", label: "Permits issued today" },
          { value: "0", label: "Routine questions sent to staff" },
          { value: "1", label: "Active closure", tone: "problem" },
        ]}
      />

      <section aria-label="Tasks" className="flex flex-col">
        <SectionHeading>Waiting for you · oldest first</SectionHeading>
        {tasks.map((task, index) => (
          <div
            key={task.title}
            className="flex flex-wrap items-center gap-x-5 gap-y-2 border-b py-4"
          >
            <StepIndex className="min-w-6">{String(index + 1).padStart(2, "0")}</StepIndex>
            <div className="flex min-w-[240px] flex-1 flex-col gap-0.5">
              <span className="text-base text-foreground">{task.title}</span>
              <span className="text-[13px] text-muted-foreground">{task.detail}</span>
            </div>
            <span className="text-[13px] text-muted-foreground">{task.due}</span>
            <Link to={task.to} className={buttonVariants({ variant: "ink", size: "sm" })}>
              Open
            </Link>
          </div>
        ))}
      </section>

      <div className="grid gap-10 md:grid-cols-2 xl:grid-cols-3">
        <section aria-label="Park status" className="flex flex-col">
          <SectionHeading>Park status now</SectionHeading>
          <Row>
            <span className="text-foreground">Block 1</span>
            <span className="font-semibold text-destructive">Closed until 6 Dec · flooding</span>
          </Row>
          <Row>
            <span className="text-foreground">Blocks 2–5</span>
            <span className="font-semibold text-primary">Open</span>
          </Row>
        </section>

        <section aria-label="Team on duty" className="flex flex-col">
          <SectionHeading>Team on duty</SectionHeading>
          {team.map((member) => (
            <Row key={member.name}>
              <span className="text-foreground">{member.name}</span>
              <span>{member.duty}</span>
            </Row>
          ))}
        </section>

        <section aria-label="Notices" className="flex flex-col">
          <SectionHeading>Notices from admin</SectionHeading>
          <div className="flex flex-col gap-0.5 border-b py-3">
            <span className="text-foreground">
              Citizen quota for Yala proposed to rise from 30% to 35%
            </span>
            <Note className="text-[13px]">Waiting for second approval · from 1 Jan</Note>
          </div>
        </section>
      </div>
    </StaffPortal>
  );
}
