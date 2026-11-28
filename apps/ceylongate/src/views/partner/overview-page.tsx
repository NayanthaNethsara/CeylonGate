import { DataSourceBadge } from "@/components/data-source-badge";
import { Persona } from "@/components/portal-layout";
import { KeyValueList, SectionCard } from "@/components/section-card";
import { StatRow } from "@/components/stat-row";
import { Note, PageHeader } from "@/components/typography";
import { Badge } from "@/components/ui/badge";
import {
  Card,
  CardAction,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import {
  Item,
  ItemActions,
  ItemContent,
  ItemDescription,
  ItemGroup,
  ItemTitle,
} from "@/components/ui/item";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { GATEWAY_URL } from "@/lib/api";
import { formatColomboDateTime } from "@/lib/format";
import {
  usePartnerBilling,
  usePartnerMe,
  usePartnerServices,
  usePartnerTasks,
  usePartnerUsage,
  useWebhook,
} from "@/lib/queries";
import { PartnerPortal } from "@/views/partner/partner-portal";

function taskBadgeVariant(status: string): "default" | "destructive" | "outline" {
  if (status === "input-required") return "destructive";
  if (status === "completed") return "outline";
  return "default";
}

export function PartnerOverviewPage() {
  const partnerMe = usePartnerMe();
  const usage = usePartnerUsage();
  const services = usePartnerServices();
  const tasks = usePartnerTasks();
  const billing = usePartnerBilling();
  const webhook = useWebhook();

  const me = partnerMe.data;
  const totalFee =
    billing.data?.reduce((sum, line) => sum + line.total_lkr, 0) ?? usage.data?.fees_lkr ?? 0;

  return (
    <PartnerPortal
      footer="Prototype. Ministry systems are sandboxed."
      actions={
        <Persona
          role={me ? `${me.status} · ${me.role}` : "Partner"}
          name={me ? `${me.partner_name} · ${me.user_name}` : "Loading…"}
        />
      }
    >
      <PageHeader
        eyebrow={me ? `${me.partner_name} · this month` : "Partner overview"}
        title={
          me
            ? `${me.partner_name} has access to ${services.data?.length ?? 0} government services`
            : "Partner overview"
        }
        description="Everything your agent did through CeylonGate, what it cost, and what is still with the government."
        action={<DataSourceBadge live={Boolean(me)} />}
      />

      <StatRow
        stats={[
          { value: String(usage.data?.bookings ?? 0), label: "Train and safari bookings" },
          { value: String(usage.data?.tasks_completed ?? 0), label: "Delegated tasks completed" },
          { value: String(usage.data?.tasks_open ?? 0), label: "Tasks still with government" },
          {
            value: `LKR ${(usage.data?.fees_lkr ?? 0).toLocaleString()}`,
            label: "Fees so far this month",
            tone: "primary",
          },
        ]}
      />

      <Card id="services">
        <CardHeader>
          <CardTitle>Services you can use</CardTitle>
          <CardDescription>
            Part of every train and park is kept for citizens and cannot be booked by partners.
          </CardDescription>
          <CardAction>
            <DataSourceBadge live={Boolean(services.data)} />
          </CardAction>
        </CardHeader>
        <CardContent>
          {(services.data?.length ?? 0) > 0 ? (
            <Table className="min-w-160">
              <TableHeader>
                <TableRow>
                  <TableHead>Service</TableHead>
                  <TableHead>Exposed as</TableHead>
                  <TableHead>Scopes</TableHead>
                  <TableHead>Fee</TableHead>
                  <TableHead>Status</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {services.data?.map((service) => (
                  <TableRow key={service.service_id}>
                    <TableCell className="text-foreground">{service.name}</TableCell>
                    <TableCell>
                      <Badge variant={service.exposure === "mcp" ? "secondary" : "outline"}>
                        {service.exposure.toUpperCase()}
                      </Badge>
                    </TableCell>
                    <TableCell>{service.scopes.join(" · ")}</TableCell>
                    <TableCell>{service.fee_note}</TableCell>
                    <TableCell>
                      <Badge variant={service.enabled ? "secondary" : "destructive"}>
                        {service.enabled ? "Enabled" : "Paused"}
                      </Badge>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          ) : (
            <Note>
              {services.isPending
                ? "Loading granted services…"
                : "No services granted to this partner yet."}
            </Note>
          )}
        </CardContent>
      </Card>

      <SectionCard title="Delegated tasks" action={<DataSourceBadge live={Boolean(tasks.data)} />}>
        {(tasks.data?.length ?? 0) > 0 ? (
          <ItemGroup className="gap-2">
            {tasks.data?.map((task) => (
              <Item key={task.task_id} variant="outline" size="sm">
                <ItemContent className="min-w-55">
                  <ItemTitle>
                    {task.task_id} · {task.skill}
                  </ItemTitle>
                  <ItemDescription>
                    {task.status_message ?? "Submitted"} · {formatColomboDateTime(task.created_at)}
                  </ItemDescription>
                </ItemContent>
                <ItemActions>
                  <Badge variant={taskBadgeVariant(task.status)}>{task.status}</Badge>
                </ItemActions>
              </Item>
            ))}
          </ItemGroup>
        ) : (
          <Note>{tasks.isPending ? "Loading delegated tasks…" : "No delegated tasks yet."}</Note>
        )}
      </SectionCard>

      <div className="grid gap-4 lg:grid-cols-2">
        <Card id="billing">
          <CardHeader>
            <CardTitle>Billing</CardTitle>
            <CardDescription>This month so far</CardDescription>
          </CardHeader>
          <CardContent>
            {(billing.data?.length ?? 0) > 0 ? (
              <KeyValueList
                items={
                  billing.data?.map((line) => ({
                    label: `${line.action} · ${line.count} × ${line.unit_fee_lkr}`,
                    value: `LKR ${line.total_lkr.toLocaleString()}`,
                  })) ?? []
                }
              />
            ) : (
              <Note>No billable events recorded this month yet.</Note>
            )}
          </CardContent>
          <CardFooter className="justify-between border-t">
            <span className="font-semibold text-foreground">Total</span>
            <span className="text-lg font-bold text-foreground">
              LKR {totalFee.toLocaleString()}
            </span>
          </CardFooter>
        </Card>

        <SectionCard title="Connect your agent">
          <KeyValueList
            items={[
              { label: "MCP endpoint", value: `${GATEWAY_URL}/mcp`, mono: true },
              {
                label: "Government agent card (A2A)",
                value: `${GATEWAY_URL}/.well-known/agent-card.json`,
                mono: true,
              },
              {
                label: "Your webhook for updates",
                value: webhook.data?.webhook_url ?? "Not configured",
                mono: true,
              },
              {
                label: "JWKS for signature verification",
                value: webhook.data?.jwks_url ?? `${GATEWAY_URL}/.well-known/jwks.json`,
                mono: true,
              },
            ]}
          />
        </SectionCard>
      </div>
    </PartnerPortal>
  );
}
