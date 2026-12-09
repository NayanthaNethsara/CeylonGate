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
import { useI18n } from "@/lib/i18n/context";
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

function originOf(url: string | null | undefined): string | null {
  if (!url) return null;
  try {
    return new URL(url).origin;
  } catch {
    return null;
  }
}

export function KeysPage() {
  const { t, formatDate, formatDateTime, formatStatus, localizeApiError } = useI18n();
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

  const environments = [
    { value: "sandbox" as const, label: t("partner.keys.sandbox") },
    { value: "production" as const, label: t("partner.keys.production") },
  ];

  const expiryOptions = [
    { value: "90", label: t("partner.keys.daysCount", { days: 90 }) },
    { value: "30", label: t("partner.keys.daysCount", { days: 30 }) },
    { value: "180", label: t("partner.keys.daysCount", { days: 180 }) },
  ];

  const grantedScopes = partnerMe.data?.scopes ?? [];
  const activeScopes = selectedScopes ?? grantedScopes;
  const visibleKeys = (credentials.data ?? []).filter((item) => item.environment === environment);
  const webhookUrlValue = webhookUrlDraft ?? webhook.data?.webhook_url ?? "";
  const webhookOrigin = originOf(webhook.data?.agent_card_url);

  const envLabel =
    environment === "production" ? t("partner.keys.production") : t("partner.keys.sandbox");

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
            label={t("partner.keys.environment")}
            choices={environments}
            value={environment}
            onChange={(value) => setEnvironment(value as Environment)}
          />
          <Persona
            role={partnerMe.data?.role}
            name={
              partnerMe.data
                ? `${partnerMe.data.partner_name} · ${partnerMe.data.user_name}`
                : t("partner.overview.partnerFallback")
            }
          />
        </>
      }
    >
      <PageHeader
        eyebrow={t("partner.keys.eyebrow", {
          env: envLabel,
          scopes: grantedScopes.length ? String(grantedScopes.length) : t("partner.keys.none"),
        })}
        title={t("partner.keys.title")}
        description={t("partner.keys.description")}
        action={
          <a href="#create" className={buttonVariants({ size: "lg" })}>
            {t("partner.keys.createCta")}
          </a>
        }
      />

      {createdSecret && (
        <Alert role="status">
          <KeyRoundIcon aria-hidden="true" />
          <AlertTitle>{t("partner.keys.newSecretTitle")}</AlertTitle>
          <AlertDescription className="flex flex-col gap-2 pt-2">
            <span>{t("partner.keys.clientId", { id: createdSecret.clientId })}</span>
            <InputGroup className="max-w-xl">
              <InputGroupInput
                readOnly
                value={createdSecret.secret}
                aria-label={t("partner.keys.clientSecretAria")}
              />
              <InputGroupAddon align="inline-end">
                <InputGroupButton type="button" onClick={() => void copySecret()}>
                  <CopyIcon aria-hidden="true" />
                  {copied ? t("partner.keys.copied") : t("partner.keys.copy")}
                </InputGroupButton>
              </InputGroupAddon>
            </InputGroup>
          </AlertDescription>
          <AlertAction>
            <Button type="button" variant="ghost" size="sm" onClick={() => setCreatedSecret(null)}>
              {t("staff.work.done")}
            </Button>
          </AlertAction>
        </Alert>
      )}

      <Card>
        <CardHeader>
          <CardTitle>{t("partner.keys.agentKeysTitle", { env: envLabel })}</CardTitle>
          <CardDescription>{t("partner.keys.agentKeysDesc")}</CardDescription>
          <Note>
            {environment === "sandbox" ? t("partner.keys.sandboxNote") : t("partner.keys.prodNote")}
          </Note>
        </CardHeader>
        <CardContent>
          {credentialAction.error && (
            <Alert variant="destructive" className="mb-4">
              <AlertDescription>{localizeApiError(credentialAction.error)}</AlertDescription>
            </Alert>
          )}
          {visibleKeys.length > 0 ? (
            <Table className="min-w-190">
              <TableHeader>
                <TableRow>
                  <TableHead>{t("admin.staff.colName")}</TableHead>
                  <TableHead>{t("partner.keys.colClientId")}</TableHead>
                  <TableHead>{t("admin.partners.colAccess")}</TableHead>
                  <TableHead>{t("partner.keys.colExpires")}</TableHead>
                  <TableHead>{t("partner.keys.colLastUsed")}</TableHead>
                  <TableHead className="text-right">{t("staff.park.colActions")}</TableHead>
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
                    <TableCell>{formatDate(key.expires_at)}</TableCell>
                    <TableCell>
                      {key.last_used_at
                        ? formatDateTime(key.last_used_at)
                        : t("partner.keys.never")}
                    </TableCell>
                    <TableCell className="text-right">
                      {key.revoked_at ? (
                        <Badge variant="destructive">{t("admin.partners.revoked")}</Badge>
                      ) : (
                        <span className="inline-flex gap-1">
                          <Button
                            type="button"
                            variant="outline"
                            size="sm"
                            disabled={credentialAction.isPending}
                            onClick={() => handleAction(key.id, "rotate", key.client_id)}
                          >
                            {t("partner.keys.rotate")}
                          </Button>
                          <Button
                            type="button"
                            variant="destructive"
                            size="sm"
                            disabled={credentialAction.isPending}
                            onClick={() => handleAction(key.id, "revoke", key.client_id)}
                          >
                            {t("partner.keys.revoke")}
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
                ? t("partner.keys.loadingKeys")
                : t("partner.keys.noKeys", { env: envLabel })}
            </Note>
          )}
        </CardContent>
      </Card>

      <div className="grid gap-4 lg:grid-cols-2">
        <Card id="create">
          <CardHeader>
            <CardTitle>{t("partner.keys.createTitle", { env: envLabel })}</CardTitle>
            <CardDescription>{t("partner.keys.secretShownOnce")}</CardDescription>
          </CardHeader>
          <form onSubmit={handleCreateKey} className="contents">
            <CardContent>
              <FieldGroup>
                {createCredential.error && (
                  <Alert variant="destructive">
                    <AlertDescription>{localizeApiError(createCredential.error)}</AlertDescription>
                  </Alert>
                )}
                <Field>
                  <FieldLabel htmlFor="key-name">{t("admin.staff.colName")}</FieldLabel>
                  <Input
                    id="key-name"
                    name="name"
                    required
                    minLength={2}
                    placeholder={t("partner.keys.namePlaceholder")}
                    value={name}
                    onChange={(event) => setName(event.target.value)}
                  />
                </Field>
                <FieldSet>
                  <FieldLegend variant="label">{t("partner.keys.accessSubset")}</FieldLegend>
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
                    <FieldLabel htmlFor="key-expiry">{t("partner.keys.expiresAfter")}</FieldLabel>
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
                    <FieldLabel htmlFor="key-ips">{t("partner.keys.allowedIps")}</FieldLabel>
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
                {createCredential.isPending
                  ? t("partner.keys.creating")
                  : t("partner.keys.createKey")}
              </Button>
            </CardFooter>
          </form>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>{t("partner.keys.updatesTitle")}</CardTitle>
            <CardDescription>{t("partner.keys.updatesDesc")}</CardDescription>
          </CardHeader>
          <CardContent className="flex flex-col gap-4">
            <form onSubmit={handleSaveWebhook} className="flex flex-col gap-3">
              {updateWebhook.error && (
                <Alert variant="destructive">
                  <AlertTitle>{t("partner.keys.webhookNotSaved")}</AlertTitle>
                  <AlertDescription>{localizeApiError(updateWebhook.error)}</AlertDescription>
                </Alert>
              )}
              {updateWebhook.isSuccess && (
                <Alert role="status">
                  <AlertDescription>{t("partner.keys.webhookSaved")}</AlertDescription>
                </Alert>
              )}
              <Field>
                <FieldLabel htmlFor="webhook-url">{t("partner.keys.webhookUrl")}</FieldLabel>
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
                    {t("partner.keys.save")}
                  </Button>
                </div>
                <FieldDescription>
                  {webhookOrigin
                    ? t("partner.keys.webhookOriginHint", { origin: webhookOrigin })
                    : t("partner.keys.webhookNoCardHint")}
                </FieldDescription>
              </Field>
            </form>
            <KeyValueList
              items={[
                {
                  label: t("partner.keys.yourAgentCard"),
                  value: webhook.data?.agent_card_url ?? t("partner.keys.notRegistered"),
                  mono: true,
                },
                {
                  label: t("partner.keys.verifySignaturesWith"),
                  value: webhook.data?.jwks_url ?? "—",
                  mono: true,
                },
              ]}
            />
          </CardContent>
          <CardFooter className="justify-between gap-3">
            <span>
              {testWebhook.data
                ? t("partner.keys.testEventResult", {
                    code: testWebhook.data.status_code ?? t("partner.keys.unreachable"),
                    status: formatStatus(testWebhook.data.status),
                  })
                : t("partner.keys.recentDeliveries", {
                    succeeded: succeededCount,
                    total: deliveries.data?.length ?? 0,
                  })}
            </span>
            <Button
              type="button"
              variant="outline"
              disabled={testWebhook.isPending}
              onClick={() => testWebhook.mutate()}
            >
              {testWebhook.isPending ? t("admin.staff.sending") : t("partner.keys.sendTestEvent")}
            </Button>
          </CardFooter>
        </Card>
      </div>

      <SectionCard title={t("partner.keys.webhookDeliveries")}>
        {retryDelivery.error && (
          <Alert variant="destructive" className="mb-3">
            <AlertDescription>{localizeApiError(retryDelivery.error)}</AlertDescription>
          </Alert>
        )}
        {(deliveries.data?.length ?? 0) > 0 ? (
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>{t("partner.keys.colEvent")}</TableHead>
                <TableHead>{t("admin.staff.colStatus")}</TableHead>
                <TableHead>{t("partner.keys.colAttempts")}</TableHead>
                <TableHead>{t("partner.keys.colLastAttempt")}</TableHead>
                <TableHead>{t("partner.keys.colErrorRetry")}</TableHead>
                <TableHead className="text-right">{t("admin.oversight.colAction")}</TableHead>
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
                        {formatStatus(delivery.status)}
                        {delivery.status_code !== null ? ` (${delivery.status_code})` : ""}
                      </Badge>
                    </TableCell>
                    <TableCell className="tabular-nums">
                      {delivery.attempt} / {delivery.max_attempts}
                    </TableCell>
                    <TableCell>{formatDateTime(delivery.delivered_at)}</TableCell>
                    <TableCell className="whitespace-normal">
                      {delivery.last_error ??
                        (delivery.next_retry_at
                          ? t("partner.keys.retryAt", {
                              time: formatDateTime(delivery.next_retry_at),
                            })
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
                          {t("partner.keys.retry")}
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
            {deliveries.isPending
              ? t("partner.keys.loadingDeliveries")
              : t("partner.keys.noDeliveries")}
          </Note>
        )}
      </SectionCard>

      <SectionCard title={t("partner.keys.keyActivity")}>
        {(activity.data?.length ?? 0) > 0 ? (
          <ItemGroup className="gap-2">
            {activity.data?.map((entry, index) => (
              <Item key={`${entry.ts}-${index}`} variant="muted" size="sm">
                <ItemContent>
                  <ItemTitle>
                    {entry.action} · {entry.resource}
                  </ItemTitle>
                  <ItemDescription>{formatDateTime(entry.ts)}</ItemDescription>
                </ItemContent>
              </Item>
            ))}
          </ItemGroup>
        ) : (
          <Note>
            {activity.isPending ? t("partner.keys.loadingActivity") : t("partner.keys.noActivity")}
          </Note>
        )}
      </SectionCard>
    </PartnerPortal>
  );
}
