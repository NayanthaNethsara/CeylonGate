import { useState, type FormEvent } from "react";
import { Note, PageHeader } from "@/components/typography";
import { Alert, AlertDescription } from "@/components/ui/alert";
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
import { Field, FieldGroup, FieldLabel } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import {
  Item,
  ItemActions,
  ItemContent,
  ItemDescription,
  ItemGroup,
  ItemTitle,
} from "@/components/ui/item";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Switch } from "@/components/ui/switch";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import type { Policies, ServiceEntry } from "@/lib/api";
import type { TranslationKey } from "@/lib/i18n/types";
import { useI18n } from "@/lib/i18n/context";
import {
  useDecideChange,
  useMe,
  usePolicies,
  useProposeChange,
  useServices,
  useSwitchService,
} from "@/lib/queries";
import { cn } from "@/lib/utils";
import { AdminPortal } from "@/views/admin/admin-portal";

type PolicyValue = Policies["values"][number];

type RuleGroupId = "citizenShare" | "fees" | "partners" | "timers" | "retention" | "eta" | "other";

const RULE_GROUPS: { id: RuleGroupId; titleKey: TranslationKey }[] = [
  { id: "citizenShare", titleKey: "admin.policies.group.citizenShare" },
  { id: "fees", titleKey: "admin.policies.group.fees" },
  { id: "partners", titleKey: "admin.policies.group.partners" },
  { id: "timers", titleKey: "admin.policies.group.timers" },
  { id: "retention", titleKey: "admin.policies.group.retention" },
  { id: "eta", titleKey: "admin.policies.etaRules" },
  { id: "other", titleKey: "admin.policies.group.other" },
];

function ruleGroupOf(key: string): RuleGroupId {
  const prefix = key.split(".")[0];
  if (prefix === "citizen_quota" || prefix === "quota" || prefix === "limits")
    return "citizenShare";
  if (prefix === "fee") return "fees";
  if (prefix === "partner" || prefix === "consent") return "partners";
  if (prefix === "timers") return "timers";
  if (prefix === "retention") return "retention";
  if (prefix === "eta") return "eta";
  return "other";
}

function formatPolicyValue(value: number, unit: string): string {
  if (unit === "ratio") return `${Math.round(value * 100)}%`;
  return `${value} ${unit}`;
}

export function PoliciesPage() {
  const { t, formatDate, formatStatus, localizeApiError } = useI18n();
  const me = useMe().data;
  const policies = usePolicies();
  const services = useServices();
  const proposeChange = useProposeChange();
  const decideChange = useDecideChange();
  const switchService = useSwitchService();

  const permissions = new Set(me?.permissions.map((item) => item.permission) ?? []);
  const proposeGrant = me?.permissions.find((item) => item.permission === "propose_policy_change");
  const canPropose = Boolean(proposeGrant);
  const canApprove = permissions.has("approve_policy_change");
  const canManagePartners = permissions.has("manage_partners");
  const myStaffId = me?.staff?.id;
  const myDepartment = me?.staff?.department_id;

  const allValues = policies.data?.values ?? [];
  const allChanges = policies.data?.changes ?? [];
  const pendingChanges = allChanges.filter((item) => item.status === "pending");
  const historyChanges = allChanges.filter((item) => item.status !== "pending");
  const proposableKeys = allValues.filter(
    (item) => proposeGrant?.scope_rule === "all" || item.department === myDepartment,
  );

  const [selectedKey, setSelectedKey] = useState("");
  const [newValue, setNewValue] = useState("");
  const [effectiveFrom, setEffectiveFrom] = useState(() =>
    new Date(Date.now() + 86_400_000).toISOString().slice(0, 10),
  );
  const [reason, setReason] = useState("");

  const [pendingSwitch, setPendingSwitch] = useState<{
    service: ServiceEntry;
    nextState: "enable" | "disable";
  } | null>(null);
  const [switchReason, setSwitchReason] = useState("");

  const activeKey = selectedKey || proposableKeys[0]?.key || "";
  const pendingRuleIds = new Set(
    pendingChanges.map((item) => item.key.split(".")[1]).filter(Boolean),
  );

  const etaRules = policies.data?.eta_rules ?? [];
  const ruleGroups = RULE_GROUPS.map((group) => ({
    ...group,
    rules: allValues.filter((rule) => ruleGroupOf(rule.key) === group.id),
  })).filter((group) => group.rules.length > 0 || (group.id === "eta" && etaRules.length > 0));

  function canProposeFor(department: string): boolean {
    return canPropose && (proposeGrant?.scope_rule === "all" || department === myDepartment);
  }

  function renderRule({
    id,
    label,
    code,
    rule,
    pending = false,
  }: {
    id: string;
    label: string;
    code?: string;
    rule?: PolicyValue;
    pending?: boolean;
  }) {
    return (
      <li key={id} className="flex flex-wrap items-center justify-between gap-x-4 gap-y-1 py-2.5">
        <div className="flex min-w-0 flex-1 basis-56 flex-col gap-0.5">
          {code && <span className="font-mono text-[11px] text-muted-foreground">{code}</span>}
          <span className="text-sm text-foreground">{label}</span>
          {rule && rule.scheduled.length > 0 && (
            <span className="text-xs text-primary">
              {t("admin.policies.scheduled", {
                items: rule.scheduled
                  .map((item) =>
                    t("admin.policies.scheduledItem", {
                      value: formatPolicyValue(item.value, rule.unit),
                      date: formatDate(item.effective_from),
                    }),
                  )
                  .join(", "),
              })}
            </span>
          )}
        </div>
        <div className="flex shrink-0 items-center gap-2">
          {pending && <Badge variant="destructive">{t("admin.policies.changePending")}</Badge>}
          {rule && (
            <span className="text-sm font-semibold whitespace-nowrap tabular-nums">
              {formatPolicyValue(rule.value, rule.unit)}
            </span>
          )}
          {rule && canProposeFor(rule.department) && (
            <Button
              type="button"
              variant="ghost"
              size="sm"
              className="text-muted-foreground hover:text-foreground"
              onClick={() => startProposalFor(rule.key, rule.value)}
            >
              {t("admin.policies.proposeChange")}
            </Button>
          )}
        </div>
      </li>
    );
  }

  function startProposalFor(key: string, currentValue: number) {
    setSelectedKey(key);
    setNewValue(String(currentValue));
    document.getElementById("propose")?.scrollIntoView({ behavior: "smooth" });
  }

  function submitProposal(event: FormEvent) {
    event.preventDefault();
    if (!activeKey) return;
    proposeChange.mutate(
      {
        key: activeKey,
        new_value: Number(newValue),
        effective_from: effectiveFrom,
        reason: reason.trim(),
      },
      {
        onSuccess: () => {
          setReason("");
          setNewValue("");
        },
      },
    );
  }

  function submitServiceSwitch(event: FormEvent) {
    event.preventDefault();
    if (!pendingSwitch) return;
    switchService.mutate(
      {
        id: pendingSwitch.service.service_id,
        state: pendingSwitch.nextState,
        reason: switchReason.trim(),
      },
      {
        onSuccess: () => {
          setPendingSwitch(null);
          setSwitchReason("");
        },
      },
    );
  }

  return (
    <AdminPortal>
      <PageHeader
        eyebrow={t("admin.policies.eyebrow")}
        title={t("admin.policies.title")}
        description={t("admin.policies.description")}
      />

      <Card>
        <CardHeader>
          <CardTitle>{t("admin.policies.waitingTitle")}</CardTitle>
          <CardDescription>{t("admin.policies.waitingDescription")}</CardDescription>
        </CardHeader>
        <CardContent className="flex flex-col gap-3">
          {decideChange.error && (
            <Alert variant="destructive">
              <AlertDescription>{localizeApiError(decideChange.error)}</AlertDescription>
            </Alert>
          )}
          {pendingChanges.length > 0 ? (
            <ItemGroup>
              {pendingChanges.map((change) => {
                const isOwnProposal = change.proposed_by === myStaffId;
                return (
                  <Item key={change.id} variant="outline">
                    <ItemContent className="min-w-65">
                      <ItemTitle className="text-sm font-normal">
                        {change.label}:{" "}
                        <span className="text-muted-foreground line-through">
                          {change.old_value}
                        </span>{" "}
                        → <strong>{change.new_value}</strong>{" "}
                        {t("admin.policies.fromDate", {
                          date: formatDate(change.effective_from),
                        })}
                      </ItemTitle>
                      <ItemDescription>{change.reason}</ItemDescription>
                    </ItemContent>
                    <ItemActions>
                      {canApprove && !isOwnProposal ? (
                        <>
                          <Button
                            type="button"
                            disabled={decideChange.isPending}
                            onClick={() =>
                              decideChange.mutate({ id: change.id, decision: "approve" })
                            }
                          >
                            {t("admin.policies.approve")}
                          </Button>
                          <Button
                            type="button"
                            variant="outline"
                            disabled={decideChange.isPending}
                            onClick={() =>
                              decideChange.mutate({ id: change.id, decision: "send-back" })
                            }
                          >
                            {t("admin.policies.sendBack")}
                          </Button>
                        </>
                      ) : (
                        <Badge variant="outline">
                          {isOwnProposal
                            ? t("admin.policies.proposedByYou")
                            : t("admin.policies.awaitingAdmin")}
                        </Badge>
                      )}
                    </ItemActions>
                  </Item>
                );
              })}
            </ItemGroup>
          ) : (
            <Note>
              {policies.isPending
                ? t("admin.policies.loadingProposals")
                : t("admin.policies.noPendingChanges")}
            </Note>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>{t("admin.policies.catalogueTitle")}</CardTitle>
          <CardDescription>{t("admin.policies.catalogueDescription")}</CardDescription>
        </CardHeader>
        <CardContent className="flex flex-col gap-4">
          {switchService.error && (
            <Alert variant="destructive">
              <AlertDescription>{localizeApiError(switchService.error)}</AlertDescription>
            </Alert>
          )}
          {pendingSwitch && (
            <form
              onSubmit={submitServiceSwitch}
              className="border border-border/60 bg-muted/45 p-4"
            >
              <FieldGroup className="gap-3">
                <Field>
                  <FieldLabel htmlFor="switch-reason">
                    {t("admin.policies.switchReasonLabel", {
                      action:
                        pendingSwitch.nextState === "enable"
                          ? t("admin.policies.switchEnableAction")
                          : t("admin.policies.switchDisableAction"),
                      service: pendingSwitch.service.name,
                    })}
                  </FieldLabel>
                  <Input
                    id="switch-reason"
                    name="reason"
                    required
                    minLength={3}
                    value={switchReason}
                    onChange={(event) => setSwitchReason(event.target.value)}
                    placeholder={t("admin.policies.switchReasonPlaceholder")}
                  />
                </Field>
                <div className="flex gap-2">
                  <Button
                    type="submit"
                    variant={pendingSwitch.nextState === "disable" ? "destructive" : "default"}
                    disabled={switchService.isPending}
                  >
                    {switchService.isPending
                      ? t("admin.policies.applying")
                      : pendingSwitch.nextState === "enable"
                        ? t("admin.policies.confirmEnable")
                        : t("admin.policies.confirmDisable")}
                  </Button>
                  <Button
                    type="button"
                    variant="outline"
                    onClick={() => {
                      setPendingSwitch(null);
                      setSwitchReason("");
                    }}
                  >
                    {t("staff.park.cancel")}
                  </Button>
                </div>
              </FieldGroup>
            </form>
          )}
          {(services.data?.length ?? 0) > 0 ? (
            <Table className="min-w-190">
              <TableHeader>
                <TableRow>
                  <TableHead>{t("admin.policies.colService")}</TableHead>
                  <TableHead>{t("admin.policies.colOwner")}</TableHead>
                  <TableHead>{t("admin.policies.colExposedAs")}</TableHead>
                  <TableHead>{t("admin.policies.colHumanRule")}</TableHead>
                  <TableHead>{t("admin.policies.colPartnerFee")}</TableHead>
                  <TableHead>{t("admin.policies.colLive")}</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {services.data?.map((service) => (
                  <TableRow key={service.service_id}>
                    <TableCell className="text-foreground">
                      <div>{service.name}</div>
                      {service.disabled_reason && (
                        <div className="text-xs text-destructive">{service.disabled_reason}</div>
                      )}
                    </TableCell>
                    <TableCell>{service.owner_department}</TableCell>
                    <TableCell>
                      <Badge variant={service.exposure === "mcp" ? "secondary" : "outline"}>
                        {service.exposure.toUpperCase()}
                      </Badge>
                    </TableCell>
                    <TableCell>{service.human_decision_rule}</TableCell>
                    <TableCell>{service.fee_note}</TableCell>
                    <TableCell>
                      <label
                        className={cn(
                          "inline-flex items-center gap-2",
                          !service.enabled && "text-destructive",
                        )}
                      >
                        <Switch
                          checked={service.enabled}
                          disabled={!canManagePartners || switchService.isPending}
                          onCheckedChange={(checked) => {
                            setPendingSwitch({
                              service,
                              nextState: checked ? "enable" : "disable",
                            });
                            setSwitchReason("");
                          }}
                          aria-label={t("admin.policies.liveAria", { name: service.name })}
                        />
                        {service.enabled ? t("admin.policies.on") : t("admin.policies.off")}
                      </label>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          ) : (
            <Note>
              {services.isPending
                ? t("admin.policies.loadingServices")
                : t("admin.policies.noServices")}
            </Note>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>{t("admin.policies.platformRules")}</CardTitle>
        </CardHeader>
        <CardContent className="gap-x-12 lg:columns-2">
          {ruleGroups.map((group) => (
            <section key={group.id} className="mb-6 break-inside-avoid">
              <h3 className="text-xs font-semibold tracking-wider text-muted-foreground uppercase">
                {t(group.titleKey)}
              </h3>
              {group.id === "eta" && (
                <p className="mt-1 text-xs text-muted-foreground">
                  {t("admin.policies.etaRulesDesc")}
                </p>
              )}
              <ul className="mt-2 divide-y divide-border/60 border-y border-border/60">
                {group.id === "eta" &&
                  etaRules.map((rule) => {
                    const value = allValues.find((item) => item.key.split(".")[1] === rule.rule_id);
                    return renderRule({
                      id: rule.rule_id,
                      code: rule.rule_id,
                      label: rule.text,
                      rule: value,
                      pending: pendingRuleIds.has(rule.rule_id),
                    });
                  })}
                {group.rules
                  .filter(
                    (rule) =>
                      group.id !== "eta" ||
                      !etaRules.some((item) => item.rule_id === rule.key.split(".")[1]),
                  )
                  .map((rule) => renderRule({ id: rule.key, label: rule.label, rule }))}
              </ul>
            </section>
          ))}
        </CardContent>
      </Card>

      {canPropose && proposableKeys.length > 0 && (
        <Card id="propose">
          <CardHeader>
            <CardTitle>{t("admin.policies.proposeTitle")}</CardTitle>
            <CardDescription>{t("admin.policies.proposeDescription")}</CardDescription>
          </CardHeader>
          <form onSubmit={submitProposal} className="contents">
            <CardContent>
              <FieldGroup className="grid gap-4 sm:grid-cols-2">
                {proposeChange.error && (
                  <Alert variant="destructive" className="sm:col-span-2">
                    <AlertDescription>{localizeApiError(proposeChange.error)}</AlertDescription>
                  </Alert>
                )}
                {proposeChange.data && (
                  <Alert role="status" className="sm:col-span-2">
                    <AlertDescription>
                      {t("admin.policies.proposalSubmitted", { id: proposeChange.data.id })}
                    </AlertDescription>
                  </Alert>
                )}
                <Field>
                  <FieldLabel htmlFor="propose-key">{t("admin.policies.policyLabel")}</FieldLabel>
                  <Select
                    items={proposableKeys.map((item) => ({ value: item.key, label: item.label }))}
                    value={activeKey}
                    onValueChange={(next) => next && setSelectedKey(next)}
                  >
                    <SelectTrigger id="propose-key" className="w-full">
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      {proposableKeys.map((item) => (
                        <SelectItem key={item.key} value={item.key}>
                          {item.label}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </Field>
                <Field>
                  <FieldLabel htmlFor="propose-value">
                    {t("admin.policies.newValueLabel")}
                  </FieldLabel>
                  <Input
                    id="propose-value"
                    name="new_value"
                    type="number"
                    step="any"
                    required
                    value={newValue}
                    onChange={(event) => setNewValue(event.target.value)}
                    placeholder="e.g. 0.35 or 250"
                  />
                </Field>
                <Field>
                  <FieldLabel htmlFor="propose-date">
                    {t("admin.policies.effectiveFromLabel")}
                  </FieldLabel>
                  <Input
                    id="propose-date"
                    name="effective_from"
                    type="date"
                    required
                    value={effectiveFrom}
                    onChange={(event) => setEffectiveFrom(event.target.value)}
                  />
                </Field>
                <Field>
                  <FieldLabel htmlFor="propose-reason">
                    {t("admin.policies.reasonLabel")}
                  </FieldLabel>
                  <Input
                    id="propose-reason"
                    name="reason"
                    required
                    minLength={5}
                    value={reason}
                    onChange={(event) => setReason(event.target.value)}
                    placeholder={t("admin.policies.reasonPlaceholder")}
                  />
                </Field>
              </FieldGroup>
            </CardContent>
            <CardFooter>
              <Button type="submit" disabled={proposeChange.isPending}>
                {proposeChange.isPending
                  ? t("admin.policies.submitting")
                  : t("admin.policies.submitProposal")}
              </Button>
            </CardFooter>
          </form>
        </Card>
      )}

      <Card>
        <CardHeader>
          <CardTitle>{t("admin.policies.changeHistory")}</CardTitle>
        </CardHeader>
        <CardContent>
          {historyChanges.length > 0 ? (
            <ItemGroup className="gap-2">
              {historyChanges.map((change) => (
                <Item key={change.id} variant="outline" size="sm">
                  <ItemContent>
                    <ItemTitle>
                      {change.label}: {change.old_value} → {change.new_value}
                    </ItemTitle>
                    <ItemDescription>
                      {formatDate(change.effective_from)} · {change.reason}
                    </ItemDescription>
                  </ItemContent>
                  <ItemActions>
                    <Badge variant={change.status === "approved" ? "secondary" : "outline"}>
                      {change.applied ? t("admin.policies.applied") : formatStatus(change.status)}
                    </Badge>
                  </ItemActions>
                </Item>
              ))}
            </ItemGroup>
          ) : (
            <Note>{t("admin.policies.noHistory")}</Note>
          )}
        </CardContent>
      </Card>
    </AdminPortal>
  );
}
