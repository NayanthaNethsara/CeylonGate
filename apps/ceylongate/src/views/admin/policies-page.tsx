import { useState, type FormEvent } from "react";
import { DataSourceBadge } from "@/components/data-source-badge";
import { Note, PageHeader } from "@/components/typography";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardAction,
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
import type { ServiceEntry } from "@/lib/api";
import { formatColomboDate } from "@/lib/format";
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

function formatPolicyValue(value: number, unit: string): string {
  if (unit === "ratio") return `${Math.round(value * 100)}%`;
  return `${value} ${unit}`;
}

export function PoliciesPage() {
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
        eyebrow="Rules the gateway enforces"
        title="Services and policies"
        description="Every change needs a second person to approve it, and takes effect on a set date. Nothing here is decided by AI."
        action={<DataSourceBadge live={Boolean(policies.data)} />}
      />

      <Card>
        <CardHeader>
          <CardTitle>Waiting for approval</CardTitle>
          <CardDescription>You cannot approve a change you proposed.</CardDescription>
        </CardHeader>
        <CardContent className="flex flex-col gap-3">
          {decideChange.error && (
            <Alert variant="destructive">
              <AlertDescription>{decideChange.error.message}</AlertDescription>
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
                        → <strong>{change.new_value}</strong> from{" "}
                        {formatColomboDate(change.effective_from)}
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
                            Approve
                          </Button>
                          <Button
                            type="button"
                            variant="outline"
                            disabled={decideChange.isPending}
                            onClick={() =>
                              decideChange.mutate({ id: change.id, decision: "send-back" })
                            }
                          >
                            Send back
                          </Button>
                        </>
                      ) : (
                        <Badge variant="outline">
                          {isOwnProposal
                            ? "Proposed by you · needs second approver"
                            : "Awaiting platform admin"}
                        </Badge>
                      )}
                    </ItemActions>
                  </Item>
                );
              })}
            </ItemGroup>
          ) : (
            <Note>{policies.isPending ? "Loading proposals…" : "No pending policy changes."}</Note>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Service catalogue</CardTitle>
          <CardDescription>
            Switching a service off stops partner and citizen access at once. Use it for outages or
            emergencies; it is logged.
          </CardDescription>
          <CardAction>
            <DataSourceBadge live={Boolean(services.data)} />
          </CardAction>
        </CardHeader>
        <CardContent className="flex flex-col gap-4">
          {switchService.error && (
            <Alert variant="destructive">
              <AlertDescription>{switchService.error.message}</AlertDescription>
            </Alert>
          )}
          {pendingSwitch && (
            <form onSubmit={submitServiceSwitch} className="border bg-muted/40 p-4">
              <FieldGroup className="gap-3">
                <Field>
                  <FieldLabel htmlFor="switch-reason">
                    Reason to {pendingSwitch.nextState} {pendingSwitch.service.name}
                  </FieldLabel>
                  <Input
                    id="switch-reason"
                    name="reason"
                    required
                    minLength={3}
                    value={switchReason}
                    onChange={(event) => setSwitchReason(event.target.value)}
                    placeholder="e.g. Flood emergency"
                  />
                </Field>
                <div className="flex gap-2">
                  <Button
                    type="submit"
                    variant={pendingSwitch.nextState === "disable" ? "destructive" : "default"}
                    disabled={switchService.isPending}
                  >
                    {switchService.isPending ? "Applying…" : `Confirm ${pendingSwitch.nextState}`}
                  </Button>
                  <Button
                    type="button"
                    variant="outline"
                    onClick={() => {
                      setPendingSwitch(null);
                      setSwitchReason("");
                    }}
                  >
                    Cancel
                  </Button>
                </div>
              </FieldGroup>
            </form>
          )}
          {(services.data?.length ?? 0) > 0 ? (
            <Table className="min-w-190">
              <TableHeader>
                <TableRow>
                  <TableHead>Service</TableHead>
                  <TableHead>Owner</TableHead>
                  <TableHead>Exposed as</TableHead>
                  <TableHead>Person must decide when</TableHead>
                  <TableHead>Partner fee</TableHead>
                  <TableHead>Live</TableHead>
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
                          aria-label={`${service.name} live`}
                        />
                        {service.enabled ? "On" : "Off"}
                      </label>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          ) : (
            <Note>{services.isPending ? "Loading services…" : "No services registered."}</Note>
          )}
        </CardContent>
      </Card>

      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Platform rules</CardTitle>
          </CardHeader>
          <CardContent>
            <ItemGroup className="gap-2">
              {allValues.map((rule) => {
                const allowed =
                  canPropose &&
                  (proposeGrant?.scope_rule === "all" || rule.department === myDepartment);
                return (
                  <Item key={rule.key} variant="muted" size="sm">
                    <ItemContent>
                      <ItemDescription>{rule.label}</ItemDescription>
                      <ItemTitle>{formatPolicyValue(rule.value, rule.unit)}</ItemTitle>
                      {rule.scheduled.length > 0 && (
                        <ItemDescription className="text-primary">
                          Scheduled:{" "}
                          {rule.scheduled
                            .map(
                              (item) =>
                                `${formatPolicyValue(item.value, rule.unit)} on ${formatColomboDate(item.effective_from)}`,
                            )
                            .join(", ")}
                        </ItemDescription>
                      )}
                    </ItemContent>
                    {allowed && (
                      <ItemActions>
                        <Button
                          type="button"
                          variant="outline"
                          size="sm"
                          onClick={() => startProposalFor(rule.key, rule.value)}
                        >
                          Propose change
                        </Button>
                      </ItemActions>
                    )}
                  </Item>
                );
              })}
            </ItemGroup>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>ETA rules</CardTitle>
            <CardDescription>A flag sends the case to an officer</CardDescription>
          </CardHeader>
          <CardContent>
            <ItemGroup className="gap-2">
              {(policies.data?.eta_rules ?? []).map((rule) => (
                <Item key={rule.rule_id} variant="muted" size="sm">
                  <ItemContent>
                    <ItemTitle>{rule.rule_id}</ItemTitle>
                    <ItemDescription>{rule.text}</ItemDescription>
                  </ItemContent>
                  {pendingRuleIds.has(rule.rule_id) && (
                    <ItemActions>
                      <Badge variant="destructive">Change pending</Badge>
                    </ItemActions>
                  )}
                </Item>
              ))}
            </ItemGroup>
          </CardContent>
        </Card>
      </div>

      {canPropose && proposableKeys.length > 0 && (
        <Card id="propose">
          <CardHeader>
            <CardTitle>Propose a policy change</CardTitle>
            <CardDescription>
              Another platform admin must approve before the effective date.
            </CardDescription>
          </CardHeader>
          <form onSubmit={submitProposal} className="contents">
            <CardContent>
              <FieldGroup className="grid gap-4 sm:grid-cols-2">
                {proposeChange.error && (
                  <Alert variant="destructive" className="sm:col-span-2">
                    <AlertDescription>{proposeChange.error.message}</AlertDescription>
                  </Alert>
                )}
                {proposeChange.data && (
                  <Alert role="status" className="sm:col-span-2">
                    <AlertDescription>
                      Proposal {proposeChange.data.id} submitted for second approval.
                    </AlertDescription>
                  </Alert>
                )}
                <Field>
                  <FieldLabel htmlFor="propose-key">Policy</FieldLabel>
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
                  <FieldLabel htmlFor="propose-value">New value</FieldLabel>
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
                  <FieldLabel htmlFor="propose-date">Effective from</FieldLabel>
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
                  <FieldLabel htmlFor="propose-reason">Reason</FieldLabel>
                  <Input
                    id="propose-reason"
                    name="reason"
                    required
                    minLength={5}
                    value={reason}
                    onChange={(event) => setReason(event.target.value)}
                    placeholder="Explain why this change is needed"
                  />
                </Field>
              </FieldGroup>
            </CardContent>
            <CardFooter>
              <Button type="submit" disabled={proposeChange.isPending}>
                {proposeChange.isPending ? "Submitting…" : "Submit proposal"}
              </Button>
            </CardFooter>
          </form>
        </Card>
      )}

      <Card>
        <CardHeader>
          <CardTitle>Change history</CardTitle>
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
                      {formatColomboDate(change.effective_from)} · {change.reason}
                    </ItemDescription>
                  </ItemContent>
                  <ItemActions>
                    <Badge variant={change.status === "approved" ? "secondary" : "outline"}>
                      {change.applied ? "applied" : change.status.replace("_", " ")}
                    </Badge>
                  </ItemActions>
                </Item>
              ))}
            </ItemGroup>
          ) : (
            <Note>No completed policy changes yet.</Note>
          )}
        </CardContent>
      </Card>
    </AdminPortal>
  );
}
