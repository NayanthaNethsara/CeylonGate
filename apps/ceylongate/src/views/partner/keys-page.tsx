import { useState, type FormEvent } from "react";
import { CopyIcon, KeyRoundIcon } from "lucide-react";
import { ChoiceToggle } from "@/components/choice-toggle";
import { Persona } from "@/components/portal-layout";
import { KeyValueList, SectionCard } from "@/components/section-card";
import { Note, PageHeader } from "@/components/typography";
import { Alert, AlertAction, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Checkbox } from "@/components/ui/checkbox";
import {
  Field,
  FieldDescription,
  FieldGroup,
  FieldLabel,
  FieldLegend,
  FieldSet,
} from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import {
  InputGroup,
  InputGroupAddon,
  InputGroupButton,
  InputGroupInput,
} from "@/components/ui/input-group";
import { Item, ItemContent, ItemDescription, ItemGroup, ItemTitle } from "@/components/ui/item";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { formatColomboDate, formatColomboDateTime } from "@/lib/format";
import {
  useCreateCredential,
  useCredentialAction,
  useCredentials,
  useKeyActivity,
  usePartnerMe,
  useRetryWebhookDelivery,
  useTestWebhook,
  useUpdateWebhook,
  useWebhook,
  useWebhookDeliveries,
} from "@/lib/queries";
import { PartnerPortal } from "@/views/partner/partner-portal";

type Environment = "sandbox" | "production";

const environments = [
  { value: "sandbox" as const, label: "Sandbox" },
  { value: "production" as const, label: "Production" },
];

const expiryOptions = [
  { value: "90", label: "90 days" },
  { value: "30", label: "30 days" },
  { value: "180", label: "180 days" },
];

function originOf(url: string | null | undefined): string | null {
  if (!url) return null;
  try {
    return new URL(url).origin;
  } catch {
    return null;
  }
}

export function KeysPage() {
  const [environment, setEnvironment] = useState<Environment>("production");
  const [createdSecret, setCreatedSecret] = useState<{ clientId: string; secret: string } | null>(
    null,
  );
  const [copied, setCopied] = useState(false);

  const [name, setName] = useState("");
  const [selectedScopes, setSelectedScopes] = useState<string[] | null>(null);
  const [expiryDays, setExpiryDays] = useState("90");
  const [ipAllowlist, setIpAllowlist] = useState("");
  const [webhookUrlDraft, setWebhookUrlDraft] = useState<string | null>(null);

  const partnerMe = usePartnerMe();
  const credentials = useCredentials();
  const createCredential = useCreateCredential();
  const credentialAction = useCredentialAction();
  const webhook = useWebhook();
  const updateWebhook = useUpdateWebhook();
  const testWebhook = useTestWebhook();
  const retryDelivery = useRetryWebhookDelivery();
  const deliveries = useWebhookDeliveries();
  const activity = useKeyActivity();

  const grantedScopes = partnerMe.data?.scopes ?? [];
  const activeScopes = selectedScopes ?? grantedScopes;
  const visibleKeys = (credentials.data ?? []).filter((item) => item.environment === environment);
  const webhookUrlValue = webhookUrlDraft ?? webhook.data?.webhook_url ?? "";
  const webhookOrigin = originOf(webhook.data?.agent_card_url);

  function handleCreateKey(event: FormEvent) {
    event.preventDefault();
    if (activeScopes.length === 0) return;
    const ips = ipAllowlist
      .split(",")
      .map((item) => item.trim())
      .filter(Boolean);
    createCredential.mutate(
      {
        name: name.trim(),
        scopes: activeScopes,
        environment,
        expires_in_days: Number(expiryDays) || 90,
        ip_allowlist: ips,
      },
      {
        onSuccess: (result) => {
          setCreatedSecret({
            clientId: result.credential.client_id,
            secret: result.client_secret,
          });
          setCopied(false);
          setName("");
          setIpAllowlist("");
        },
      },
    );
  }

  function handleAction(id: string, action: "rotate" | "revoke", clientId: string) {
    credentialAction.mutate(
      { id, action },
      {
        onSuccess: (result) => {
          if (action === "rotate" && result.client_secret) {
            setCreatedSecret({ clientId, secret: result.client_secret });
            setCopied(false);
          }
        },
      },
    );
  }

  function handleSaveWebhook(event: FormEvent) {
    event.preventDefault();
    if (!webhookUrlValue.trim()) return;
    updateWebhook.mutate({
      webhook_url: webhookUrlValue.trim(),
      events: webhook.data?.events ?? ["task.updated", "service.closure"],
    });
  }

  async function copySecret() {
    if (!createdSecret) return;
    await navigator.clipboard.writeText(createdSecret.secret);
    setCopied(true);
  }

  const succeededCount = (deliveries.data ?? []).filter(
    (item) => item.status_code !== null && item.status_code >= 200 && item.status_code < 300,
  ).length;

  return (
    <PartnerPortal
      actions={
        <>
          <ChoiceToggle
            label="Environment"
            choices={environments}
            value={environment}
            onChange={(value) => setEnvironment(value as Environment)}
          />
          <Persona
            role={partnerMe.data?.role}
            name={
              partnerMe.data
                ? `${partnerMe.data.partner_name} · ${partnerMe.data.user_name}`
                : "Partner"
            }
          />
        </>
      }
    >
      <PageHeader
        eyebrow={`${environment === "production" ? "Production" : "Sandbox"} · granted: ${grantedScopes.join(", ") || "none"}`}
        title="API keys and agents"
        description="Each agent gets its own identity. Keys can only use the access the government granted you."
        action={
          <a href="#create" className={buttonVariants({ size: "lg" })}>
            Create agent key
          </a>
        }
      />

      {createdSecret && (
        <Alert role="status">
          <KeyRoundIcon aria-hidden="true" />
          <AlertTitle>New key secret · copy it now, it will not be shown again</AlertTitle>
          <AlertDescription className="flex flex-col gap-2 pt-2">
            <span>Client ID: {createdSecret.clientId}</span>
            <InputGroup className="max-w-xl">
              <InputGroupInput readOnly value={createdSecret.secret} aria-label="Client secret" />
              <InputGroupAddon align="inline-end">
                <InputGroupButton type="button" onClick={() => void copySecret()}>
                  <CopyIcon aria-hidden="true" />
                  {copied ? "Copied" : "Copy"}
                </InputGroupButton>
              </InputGroupAddon>
            </InputGroup>
          </AlertDescription>
          <AlertAction>
            <Button type="button" variant="ghost" size="sm" onClick={() => setCreatedSecret(null)}>
              Done
            </Button>
          </AlertAction>
        </Alert>
      )}

      <Card>
        <CardHeader>
          <CardTitle>Agent keys ({environment})</CardTitle>
          <CardDescription>
            Keys get short-lived tokens from the government identity server. Booking still needs
            each guest's consent.
          </CardDescription>
          <Note>
            {environment === "sandbox"
              ? "Calls with sandbox keys must send the header X-CG-Environment: sandbox, or they are refused with WRONG_ENVIRONMENT."
              : "Calls with production keys omit X-CG-Environment or send production."}
          </Note>
        </CardHeader>
        <CardContent>
          {credentialAction.error && (
            <Alert variant="destructive" className="mb-4">
              <AlertDescription>{credentialAction.error.message}</AlertDescription>
            </Alert>
          )}
          {visibleKeys.length > 0 ? (
            <Table className="min-w-190">
              <TableHeader>
                <TableRow>
                  <TableHead>Name</TableHead>
                  <TableHead>Client ID</TableHead>
                  <TableHead>Access</TableHead>
                  <TableHead>Expires</TableHead>
                  <TableHead>Last used</TableHead>
                  <TableHead className="text-right">Actions</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {visibleKeys.map((key) => (
                  <TableRow key={key.id}>
                    <TableCell className="font-medium text-foreground">{key.name}</TableCell>
                    <TableCell className="font-mono text-xs">{key.client_id}</TableCell>
                    <TableCell className="font-mono text-xs whitespace-normal">
                      {key.scopes.join(" · ")}
                    </TableCell>
                    <TableCell>{formatColomboDate(key.expires_at)}</TableCell>
                    <TableCell>
                      {key.last_used_at ? formatColomboDateTime(key.last_used_at) : "Never"}
                    </TableCell>
                    <TableCell className="text-right">
                      {key.revoked_at ? (
                        <Badge variant="destructive">Revoked</Badge>
                      ) : (
                        <span className="inline-flex gap-1">
                          <Button
                            type="button"
                            variant="outline"
                            size="sm"
                            disabled={credentialAction.isPending}
                            onClick={() => handleAction(key.id, "rotate", key.client_id)}
                          >
                            Rotate
                          </Button>
                          <Button
                            type="button"
                            variant="destructive"
                            size="sm"
                            disabled={credentialAction.isPending}
                            onClick={() => handleAction(key.id, "revoke", key.client_id)}
                          >
                            Revoke
                          </Button>
                        </span>
                      )}
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          ) : (
            <Note>
              {credentials.isPending
                ? "Loading agent keys…"
                : `No ${environment} keys created yet.`}
            </Note>
          )}
        </CardContent>
      </Card>

      <div className="grid gap-4 lg:grid-cols-2">
        <Card id="create">
          <CardHeader>
            <CardTitle>Create agent key ({environment})</CardTitle>
            <CardDescription>The secret is shown once.</CardDescription>
          </CardHeader>
          <form onSubmit={handleCreateKey} className="contents">
            <CardContent>
              <FieldGroup>
                {createCredential.error && (
                  <Alert variant="destructive">
                    <AlertDescription>{createCredential.error.message}</AlertDescription>
                  </Alert>
                )}
                <Field>
                  <FieldLabel htmlFor="key-name">Name</FieldLabel>
                  <Input
                    id="key-name"
                    name="name"
                    required
                    minLength={2}
                    placeholder="e.g. Booking agent"
                    value={name}
                    onChange={(event) => setName(event.target.value)}
                  />
                </Field>
                <FieldSet>
                  <FieldLegend variant="label">Access (subset of granted scopes)</FieldLegend>
                  {grantedScopes.map((scope) => (
                    <Field key={scope} orientation="horizontal">
                      <Checkbox
                        id={`key-scope-${scope}`}
                        checked={activeScopes.includes(scope)}
                        onCheckedChange={(checked) =>
                          setSelectedScopes(
                            checked
                              ? [...activeScopes, scope]
                              : activeScopes.filter((item) => item !== scope),
                          )
                        }
                      />
                      <FieldLabel htmlFor={`key-scope-${scope}`} className="font-normal">
                        {scope}
                      </FieldLabel>
                    </Field>
                  ))}
                </FieldSet>
                <div className="grid gap-4 sm:grid-cols-2">
                  <Field>
                    <FieldLabel htmlFor="key-expiry">Expires after</FieldLabel>
                    <Select
                      items={expiryOptions}
                      value={expiryDays}
                      onValueChange={(next) => next && setExpiryDays(next)}
                    >
                      <SelectTrigger id="key-expiry" className="w-full">
                        <SelectValue />
                      </SelectTrigger>
                      <SelectContent>
                        {expiryOptions.map((option) => (
                          <SelectItem key={option.value} value={option.value}>
                            {option.label}
                          </SelectItem>
                        ))}
                      </SelectContent>
                    </Select>
                  </Field>
                  <Field>
                    <FieldLabel htmlFor="key-ips">Allowed IP CIDRs (optional)</FieldLabel>
                    <Input
                      id="key-ips"
                      name="ip_allowlist"
                      autoCorrect="off"
                      autoCapitalize="none"
                      spellCheck={false}
                      value={ipAllowlist}
                      onChange={(event) => setIpAllowlist(event.target.value)}
                      placeholder="203.0.113.0/24"
                    />
                  </Field>
                </div>
              </FieldGroup>
            </CardContent>
            <CardFooter>
              <Button
                type="submit"
                size="lg"
                disabled={createCredential.isPending || activeScopes.length === 0}
              >
                {createCredential.isPending ? "Creating…" : "Create key"}
              </Button>
            </CardFooter>
          </form>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Updates from the government</CardTitle>
            <CardDescription>Task updates · service closures · booking changes</CardDescription>
          </CardHeader>
          <CardContent className="flex flex-col gap-4">
            <form onSubmit={handleSaveWebhook} className="flex flex-col gap-3">
              {updateWebhook.error && (
                <Alert variant="destructive">
                  <AlertTitle>Webhook not saved</AlertTitle>
                  <AlertDescription>{updateWebhook.error.message}</AlertDescription>
                </Alert>
              )}
              {updateWebhook.isSuccess && (
                <Alert role="status">
                  <AlertDescription>Webhook settings saved.</AlertDescription>
                </Alert>
              )}
              <Field>
                <FieldLabel htmlFor="webhook-url">Webhook URL</FieldLabel>
                <div className="flex gap-2">
                  <Input
                    id="webhook-url"
                    name="webhook_url"
                    type="url"
                    required
                    autoCorrect="off"
                    autoCapitalize="none"
                    spellCheck={false}
                    value={webhookUrlValue}
                    onChange={(event) => setWebhookUrlDraft(event.target.value)}
                    placeholder="http://localhost:8100/webhooks/ceylongate"
                  />
                  <Button type="submit" variant="outline" disabled={updateWebhook.isPending}>
                    Save
                  </Button>
                </div>
                <FieldDescription>
                  {webhookOrigin
                    ? `Must be on ${webhookOrigin}, the host registered for your agent.`
                    : "Register an agent card before setting a webhook."}
                </FieldDescription>
              </Field>
            </form>
            <KeyValueList
              items={[
                {
                  label: "Your agent card",
                  value: webhook.data?.agent_card_url ?? "Not registered",
                  mono: true,
                },
                {
                  label: "Verify signatures with",
                  value: webhook.data?.jwks_url ?? "—",
                  mono: true,
                },
              ]}
            />
          </CardContent>
          <CardFooter className="justify-between gap-3">
            <span>
              {testWebhook.data
                ? `Test event: ${testWebhook.data.status_code ?? "unreachable"} (${testWebhook.data.status})`
                : `Recent deliveries: ${succeededCount} of ${deliveries.data?.length ?? 0} succeeded`}
            </span>
            <Button
              type="button"
              variant="outline"
              disabled={testWebhook.isPending}
              onClick={() => testWebhook.mutate()}
            >
              {testWebhook.isPending ? "Sending…" : "Send test event"}
            </Button>
          </CardFooter>
        </Card>
      </div>

      <SectionCard title="Webhook deliveries">
        {retryDelivery.error && (
          <Alert variant="destructive" className="mb-3">
            <AlertDescription>{retryDelivery.error.message}</AlertDescription>
          </Alert>
        )}
        {(deliveries.data?.length ?? 0) > 0 ? (
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Event</TableHead>
                <TableHead>Status</TableHead>
                <TableHead>Attempts</TableHead>
                <TableHead>Last attempt</TableHead>
                <TableHead>Error / Next retry</TableHead>
                <TableHead className="text-right">Action</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {deliveries.data?.map((delivery) => {
                const badgeVariant =
                  delivery.status === "delivered"
                    ? "secondary"
                    : delivery.status === "failed"
                      ? "destructive"
                      : "outline";
                return (
                  <TableRow key={delivery.id}>
                    <TableCell className="text-foreground">{delivery.event_type}</TableCell>
                    <TableCell>
                      <Badge variant={badgeVariant}>
                        {delivery.status}
                        {delivery.status_code !== null ? ` (${delivery.status_code})` : ""}
                      </Badge>
                    </TableCell>
                    <TableCell className="tabular-nums">
                      {delivery.attempt} / {delivery.max_attempts}
                    </TableCell>
                    <TableCell>{formatColomboDateTime(delivery.delivered_at)}</TableCell>
                    <TableCell className="whitespace-normal">
                      {delivery.last_error ??
                        (delivery.next_retry_at
                          ? `Retry at ${formatColomboDateTime(delivery.next_retry_at)}`
                          : "—")}
                    </TableCell>
                    <TableCell className="text-right">
                      {delivery.status !== "delivered" ? (
                        <Button
                          type="button"
                          variant="outline"
                          size="sm"
                          disabled={retryDelivery.isPending}
                          onClick={() => retryDelivery.mutate({ id: delivery.id })}
                        >
                          Retry
                        </Button>
                      ) : (
                        "—"
                      )}
                    </TableCell>
                  </TableRow>
                );
              })}
            </TableBody>
          </Table>
        ) : (
          <Note>
            {deliveries.isPending ? "Loading deliveries…" : "No webhook deliveries recorded yet."}
          </Note>
        )}
      </SectionCard>

      <SectionCard title="Key activity">
        {(activity.data?.length ?? 0) > 0 ? (
          <ItemGroup className="gap-2">
            {activity.data?.map((entry, index) => (
              <Item key={`${entry.ts}-${index}`} variant="muted" size="sm">
                <ItemContent>
                  <ItemTitle>
                    {entry.action} · {entry.resource}
                  </ItemTitle>
                  <ItemDescription>{formatColomboDateTime(entry.ts)}</ItemDescription>
                </ItemContent>
              </Item>
            ))}
          </ItemGroup>
        ) : (
          <Note>
            {activity.isPending ? "Loading key activity…" : "No key events recorded yet."}
          </Note>
        )}
      </SectionCard>
    </PartnerPortal>
  );
}
