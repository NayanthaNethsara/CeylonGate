import { Persona } from "@/components/portal-layout";
import { KeyValueList, SectionCard } from "@/components/section-card";
import { StatRow } from "@/components/stat-row";
import { Note, PageHeader } from "@/components/typography";
import { Badge } from "@/components/ui/badge";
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
import { useI18n } from "@/lib/i18n/context";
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
  const { t, formatDateTime, formatCurrency, formatStatus } = useI18n();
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
      actions={
        <Persona
          role={
            me ? `${formatStatus(me.status)} · ${me.role}` : t("partner.overview.partnerFallback")
          }
          name={me ? `${me.partner_name} · ${me.user_name}` : t("partner.overview.loading")}
        />
      }
    >
      <PageHeader
        eyebrow={
          me
            ? t("partner.overview.eyebrowMonth", { name: me.partner_name })
            : t("partner.overview.eyebrowDefault")
        }
        title={
          me
            ? t("partner.overview.titleWithName", {
                name: me.partner_name,
                count: services.data?.length ?? 0,
              })
            : t("partner.overview.eyebrowDefault")
        }
        description={t("partner.overview.description")}
      />

      <StatRow
        stats={[
          { value: String(usage.data?.bookings ?? 0), label: t("partner.overview.statBookings") },
          {
            value: String(usage.data?.tasks_completed ?? 0),
            label: t("partner.overview.statTasksCompleted"),
          },
          {
            value: String(usage.data?.tasks_open ?? 0),
            label: t("partner.overview.statTasksOpen"),
          },
          {
            value: formatCurrency(usage.data?.fees_lkr ?? 0),
            label: t("partner.overview.statFeesMonth"),
            tone: "primary",
          },
        ]}
      />

      <Card id="services">
        <CardHeader>
          <CardTitle>{t("partner.overview.servicesTitle")}</CardTitle>
          <CardDescription>{t("partner.overview.servicesDesc")}</CardDescription>
        </CardHeader>
        <CardContent>
          {(services.data?.length ?? 0) > 0 ? (
            <Table className="min-w-160">
              <TableHeader>
                <TableRow>
                  <TableHead>{t("admin.policies.colService")}</TableHead>
                  <TableHead>{t("admin.policies.colExposedAs")}</TableHead>
                  <TableHead>{t("partner.overview.colScopes")}</TableHead>
                  <TableHead>{t("partner.overview.colFee")}</TableHead>
                  <TableHead>{t("admin.staff.colStatus")}</TableHead>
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
                        {service.enabled
                          ? t("partner.overview.enabled")
                          : t("partner.overview.paused")}
                      </Badge>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          ) : (
            <Note>
              {services.isPending
                ? t("partner.overview.loadingServices")
                : t("partner.overview.noServices")}
            </Note>
          )}
        </CardContent>
      </Card>

      <SectionCard title={t("partner.overview.delegatedTasks")}>
        {(tasks.data?.length ?? 0) > 0 ? (
          <ItemGroup className="gap-2">
            {tasks.data?.map((task) => (
              <Item key={task.task_id} variant="outline" size="sm">
                <ItemContent className="min-w-55">
                  <ItemTitle className="font-mono text-xs">
                    {task.task_id} · {task.skill}
                  </ItemTitle>
                  <ItemDescription>
                    {task.status_message ?? t("partner.overview.submitted")} ·{" "}
                    {formatDateTime(task.created_at)}
                  </ItemDescription>
                </ItemContent>
                <ItemActions>
                  <Badge variant={taskBadgeVariant(task.status)}>{formatStatus(task.status)}</Badge>
                </ItemActions>
              </Item>
            ))}
          </ItemGroup>
        ) : (
          <Note>
            {tasks.isPending ? t("partner.overview.loadingTasks") : t("partner.overview.noTasks")}
          </Note>
        )}
      </SectionCard>

      <div className="grid gap-4 lg:grid-cols-2">
        <Card id="billing">
          <CardHeader>
            <CardTitle>{t("partner.overview.billingTitle")}</CardTitle>
            <CardDescription>{t("partner.overview.thisMonthSoFar")}</CardDescription>
          </CardHeader>
          <CardContent>
            {(billing.data?.length ?? 0) > 0 ? (
              <KeyValueList
                items={
                  billing.data?.map((line) => ({
                    label: `${line.action} · ${line.count} × ${line.unit_fee_lkr}`,
                    value: formatCurrency(line.total_lkr),
                  })) ?? []
                }
              />
            ) : (
              <Note>{t("partner.overview.noBillableEvents")}</Note>
            )}
          </CardContent>
          <CardFooter className="justify-between border-t">
            <span className="font-semibold text-foreground">{t("partner.overview.total")}</span>
            <span className="text-lg font-bold text-foreground tabular-nums">
              {formatCurrency(totalFee)}
            </span>
          </CardFooter>
        </Card>

        <SectionCard title={t("partner.overview.connectAgentTitle")}>
          <KeyValueList
            items={[
              {
                label: t("partner.overview.mcpEndpoint"),
                value: `${GATEWAY_URL}/mcp`,
                mono: true,
              },
              {
                label: t("partner.overview.govAgentCard"),
                value: `${GATEWAY_URL}/.well-known/agent-card.json`,
                mono: true,
              },
              {
                label: t("partner.overview.webhookForUpdates"),
                value: webhook.data?.webhook_url ?? t("partner.overview.notConfigured"),
                mono: true,
              },
              {
                label: t("partner.overview.jwksLabel"),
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
