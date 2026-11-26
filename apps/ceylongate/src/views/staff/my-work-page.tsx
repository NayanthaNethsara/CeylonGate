import { Link } from "react-router";
import { DataSourceBadge } from "@/components/data-source-badge";
import { KeyValueList, SectionCard, type KeyValue } from "@/components/section-card";
import { StatRow } from "@/components/stat-row";
import { PageHeader, StepIndex } from "@/components/typography";
import { buttonVariants } from "@/components/ui/button";
import {
  Item,
  ItemActions,
  ItemContent,
  ItemDescription,
  ItemGroup,
  ItemMedia,
  ItemTitle,
} from "@/components/ui/item";
import { parkBlockRows } from "@/lib/park-status";
import { useYalaBlocks } from "@/lib/queries";
import { StaffPortal } from "@/views/staff/staff-portal";
import { padIndex } from "@/lib/format";

const demoParkStatus: KeyValue[] = [
  { label: "Block 1", value: "Closed until 6 Dec · flooding", tone: "problem" },
  { label: "Blocks 2–5", value: "Open", tone: "primary" },
];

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

export function MyWorkPage() {
  const blocks = useYalaBlocks();

  return (
    <StaffPortal role="warden" footer="Prototype. Ministry systems are sandboxed. Demo data.">
      <PageHeader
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

      <SectionCard title="Waiting for you" description="Oldest first">
        <ItemGroup>
          {tasks.map((task, index) => (
            <Item key={task.title} variant="outline">
              <ItemMedia>
                <StepIndex>{padIndex(index)}</StepIndex>
              </ItemMedia>
              <ItemContent className="min-w-55">
                <ItemTitle>{task.title}</ItemTitle>
                <ItemDescription>{task.detail}</ItemDescription>
              </ItemContent>
              <ItemActions>
                <span className="text-muted-foreground">{task.due}</span>
                <Link to={task.to} className={buttonVariants({ variant: "outline" })}>
                  Open
                </Link>
              </ItemActions>
            </Item>
          ))}
        </ItemGroup>
      </SectionCard>

      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        <SectionCard
          title="Park status now"
          action={<DataSourceBadge live={Boolean(blocks.data)} />}
        >
          <KeyValueList items={blocks.data ? parkBlockRows(blocks.data) : demoParkStatus} />
        </SectionCard>
        <SectionCard title="Team on duty">
          <KeyValueList
            items={[
              { label: "S. Fernando", value: "Ranger · Block 5 gate" },
              { label: "M. Nawaz", value: "Permit counter" },
            ]}
          />
        </SectionCard>
        <SectionCard title="Notices from admin">
          <Item variant="muted" size="sm">
            <ItemContent>
              <ItemTitle>Citizen quota for Yala proposed to rise from 30% to 35%</ItemTitle>
              <ItemDescription>Waiting for second approval · from 1 Jan</ItemDescription>
            </ItemContent>
          </Item>
        </SectionCard>
      </div>
    </StaffPortal>
  );
}
