import { useState, type FormEvent } from "react";
import { CopyIcon, KeyRoundIcon } from "lucide-react";
import { ChoiceToggle } from "@/components/choice-toggle";
import { Persona } from "@/components/portal-layout";
import { KeyValueList, SectionCard } from "@/components/section-card";
import { PageHeader } from "@/components/typography";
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
import { Field, FieldGroup, FieldLabel, FieldLegend, FieldSet } from "@/components/ui/field";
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
import { PartnerPortal } from "@/views/partner/partner-portal";

type Environment = "sandbox" | "production";

type AgentKey = {
  name: string;
  clientId: string;
  access: string;
  expires: string;
  lastUsed: string;
  revoked?: boolean;
};

const environments = [
  { value: "sandbox" as const, label: "Sandbox" },
  { value: "production" as const, label: "Production" },
];

const grantedScopes = [
  "railways:read · railways:book",
  "wildlife:read · wildlife:book",
  "immigration:eta.submit",
];

const expiryOptions = [
  { value: "90", label: "90 days" },
  { value: "30", label: "30 days" },
  { value: "180", label: "180 days" },
];

const initialKeys: AgentKey[] = [
  {
    name: "Concierge agent",
    clientId: "cl_cinnamon_concierge_01",
    access: "railways · wildlife · eta",
    expires: "28 Feb 2027",
    lastUsed: "2 min ago",
  },
  {
    name: "Concierge agent (new)",
    clientId: "cl_cinnamon_concierge_02",
    access: "railways · wildlife · eta",
    expires: "2 Mar 2027",
    lastUsed: "Never",
  },
  {
    name: "Front desk lookups",
    clientId: "cl_cinnamon_frontdesk",
    access: "railways:read · wildlife:read",
    expires: "15 Jan 2027",
    lastUsed: "Yesterday",
  },
];

const initialActivity = [
  { time: "Today 14:10", event: "Key cl_cinnamon_concierge_02 created by S. de Mel" },
  { time: "29 Nov 09:02", event: "Sandbox key revoked after test run" },
];

function newSecret(environment: Environment) {
  const alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789";
  const random = crypto.getRandomValues(new Uint8Array(32));
  const body = Array.from(random, (value) => alphabet[value % alphabet.length]).join("");
  return `cg_${environment === "production" ? "live" : "test"}_${body}`;
}

function shortScope(scope: string) {
  return scope.startsWith("immigration") ? "eta" : scope.split(":")[0];
}

export function KeysPage() {
  const [environment, setEnvironment] = useState<Environment>("production");
  const [keys, setKeys] = useState(initialKeys);
  const [activity, setActivity] = useState(initialActivity);
  const [created, setCreated] = useState<{ clientId: string; secret: string } | null>({
    clientId: "cl_cinnamon_concierge_02",
    secret: "cg_live_8Hq2vR7mTz4xP1nL9aWc6YbE3kUo5sJd",
  });
  const [copied, setCopied] = useState(false);
  const [name, setName] = useState("");
  const [scopes, setScopes] = useState(grantedScopes.slice(0, 2));
  const [testSent, setTestSent] = useState(false);

  function log(event: string) {
    setActivity([{ time: "Just now", event }, ...activity]);
  }

  function reveal(clientId: string) {
    setCreated({ clientId, secret: newSecret(environment) });
    setCopied(false);
  }

  function createKey(event: FormEvent) {
    event.preventDefault();
    const label = name.trim() || "Booking agent";
    const clientId = `cl_cinnamon_${label.toLowerCase().replace(/[^a-z0-9]+/g, "_")}`;
    setKeys([
      ...keys,
      {
        name: label,
        clientId,
        access: scopes.map(shortScope).join(" · "),
        expires: "In 90 days",
        lastUsed: "Never",
      },
    ]);
    reveal(clientId);
    setName("");
    log(`Key ${clientId} created by S. de Mel`);
  }

  function revoke(clientId: string) {
    setKeys(keys.map((key) => (key.clientId === clientId ? { ...key, revoked: true } : key)));
    log(`Key ${clientId} revoked by S. de Mel`);
  }

  function rotate(clientId: string) {
    reveal(clientId);
    log(`Key ${clientId} rotated by S. de Mel`);
  }

  async function copySecret() {
    if (!created) return;
    await navigator.clipboard.writeText(created.secret);
    setCopied(true);
  }

  return (
    <PartnerPortal
      footer="Prototype. Ministry systems are sandboxed. Demo data, not real keys."
      actions={
        <>
          <ChoiceToggle
            label="Environment"
            choices={environments}
            value={environment}
            onChange={setEnvironment}
          />
          <Persona name="Cinnamon Life · S. de Mel (developer)" />
        </>
      }
    >
      <PageHeader
        eyebrow={`${environment === "production" ? "Production" : "Sandbox"} · granted: railways, wildlife, immigration:eta.submit`}
        title="API keys and agents"
        description="Each agent gets its own identity. Keys can only use the access the government granted you."
        action={
          <a href="#create" className={buttonVariants({ size: "lg" })}>
            Create agent key
          </a>
        }
      />

      {created && (
        <Alert>
          <KeyRoundIcon aria-hidden="true" />
          <AlertTitle>New key created · copy the secret now, it will not be shown again</AlertTitle>
          <AlertDescription className="flex flex-col gap-2 pt-2">
            <span>Client ID: {created.clientId}</span>
            <InputGroup className="max-w-xl">
              <InputGroupInput readOnly value={created.secret} aria-label="Client secret" />
              <InputGroupAddon align="inline-end">
                <InputGroupButton onClick={copySecret}>
                  <CopyIcon aria-hidden="true" />
                  {copied ? "Copied" : "Copy"}
                </InputGroupButton>
              </InputGroupAddon>
            </InputGroup>
          </AlertDescription>
          <AlertAction>
            <Button variant="ghost" size="sm" onClick={() => setCreated(null)}>
              Done
            </Button>
          </AlertAction>
        </Alert>
      )}

      <Card>
        <CardHeader>
          <CardTitle>Agent keys</CardTitle>
          <CardDescription>
            Keys get short-lived tokens from the government identity server. Booking still needs
            each guest's consent.
          </CardDescription>
        </CardHeader>
        <CardContent>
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
              {keys.map((key) => (
                <TableRow key={key.clientId}>
                  <TableCell className="text-foreground">{key.name}</TableCell>
                  <TableCell>{key.clientId}</TableCell>
                  <TableCell>{key.access}</TableCell>
                  <TableCell>{key.expires}</TableCell>
                  <TableCell>{key.lastUsed}</TableCell>
                  <TableCell className="text-right">
                    {key.revoked ? (
                      <Badge variant="destructive">Revoked</Badge>
                    ) : (
                      <span className="inline-flex gap-1">
                        <Button variant="outline" size="sm" onClick={() => rotate(key.clientId)}>
                          Rotate
                        </Button>
                        <Button
                          variant="destructive"
                          size="sm"
                          onClick={() => revoke(key.clientId)}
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
        </CardContent>
      </Card>

      <div className="grid gap-4 lg:grid-cols-2">
        <Card id="create">
          <CardHeader>
            <CardTitle>Create agent key</CardTitle>
            <CardDescription>The secret is shown once.</CardDescription>
          </CardHeader>
          <form onSubmit={createKey} className="contents">
            <CardContent>
              <FieldGroup>
                <Field>
                  <FieldLabel htmlFor="key-name">Name</FieldLabel>
                  <Input
                    id="key-name"
                    placeholder="e.g. Booking agent"
                    value={name}
                    onChange={(event) => setName(event.target.value)}
                  />
                </Field>
                <FieldSet>
                  <FieldLegend variant="label">Access (only what you were granted)</FieldLegend>
                  {grantedScopes.map((scope) => (
                    <Field key={scope} orientation="horizontal">
                      <Checkbox
                        id={scope}
                        checked={scopes.includes(scope)}
                        onCheckedChange={(checked) =>
                          setScopes(
                            checked ? [...scopes, scope] : scopes.filter((item) => item !== scope),
                          )
                        }
                      />
                      <FieldLabel htmlFor={scope} className="font-normal">
                        {scope}
                      </FieldLabel>
                    </Field>
                  ))}
                </FieldSet>
                <div className="grid gap-4 sm:grid-cols-2">
                  <Field>
                    <FieldLabel htmlFor="key-expiry">Expires after</FieldLabel>
                    <Select items={expiryOptions} defaultValue="90">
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
                    <FieldLabel htmlFor="key-ips">Allowed IP addresses (optional)</FieldLabel>
                    <Input id="key-ips" placeholder="203.0.113.0/24" />
                  </Field>
                </div>
              </FieldGroup>
            </CardContent>
            <CardFooter>
              <Button type="submit" size="lg" disabled={scopes.length === 0}>
                Create key
              </Button>
            </CardFooter>
          </form>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Updates from the government</CardTitle>
            <CardDescription>Task updates · service closures · booking changes</CardDescription>
          </CardHeader>
          <CardContent className="flex flex-col gap-3">
            <KeyValueList
              items={[
                {
                  label: "Webhook URL",
                  value: "https://concierge.cinnamon.demo/webhooks/ceylongate",
                  mono: true,
                },
                {
                  label: "Your agent card",
                  value: "https://concierge.cinnamon.demo/.well-known/agent-card.json",
                  mono: true,
                },
                {
                  label: "Check our signature with",
                  value: "https://gate.gov.lk.demo/.well-known/jwks.json",
                  mono: true,
                },
              ]}
            />
            <Badge variant="secondary">Agent card verified · answers proof of accommodation</Badge>
          </CardContent>
          <CardFooter className="justify-between gap-3">
            <span>
              {testSent
                ? "Test event delivered · 21 of 21 succeeded"
                : "Last 20 deliveries: 20 succeeded"}
            </span>
            <Button variant="outline" onClick={() => setTestSent(true)}>
              Send test event
            </Button>
          </CardFooter>
        </Card>
      </div>

      <SectionCard title="Key activity">
        <ItemGroup className="gap-2">
          {activity.map((entry) => (
            <Item key={`${entry.time}-${entry.event}`} variant="muted" size="sm">
              <ItemContent>
                <ItemTitle>{entry.event}</ItemTitle>
                <ItemDescription>{entry.time}</ItemDescription>
              </ItemContent>
            </Item>
          ))}
        </ItemGroup>
      </SectionCard>
    </PartnerPortal>
  );
}
