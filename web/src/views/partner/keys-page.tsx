import { useState, type FormEvent } from "react";
import { Field } from "@/components/field";
import { Persona } from "@/components/portal-layout";
import { Segmented } from "@/components/segmented";
import { Eyebrow, Note, PageIntro, SectionHeading, Tag } from "@/components/typography";
import { Button, buttonVariants } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Label } from "@/components/ui/label";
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

const webhook = [
  {
    label: "Webhook URL",
    value: "https://concierge.cinnamon.demo/webhooks/ceylongate",
    mono: true,
  },
  { label: "Events", value: "Task updates · service closures · booking changes" },
  {
    label: "Check our signature with",
    value: "https://gate.gov.lk.demo/.well-known/jwks.json",
    mono: true,
  },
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
    setCreated({ clientId, secret: newSecret(environment) });
    setCopied(false);
    setName("");
    log(`Key ${clientId} created by S. de Mel`);
  }

  function revoke(clientId: string) {
    setKeys(keys.map((key) => (key.clientId === clientId ? { ...key, revoked: true } : key)));
    log(`Key ${clientId} revoked by S. de Mel`);
  }

  function rotate(clientId: string) {
    setCreated({ clientId, secret: newSecret(environment) });
    setCopied(false);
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
          <Segmented
            label="Environment"
            size="sm"
            options={environments}
            value={environment}
            onChange={setEnvironment}
          />
          <Persona name="Cinnamon Life · S. de Mel (developer)" />
        </>
      }
    >
      <PageIntro
        eyebrow={`${environment === "production" ? "Production" : "Sandbox"} · granted: railways, wildlife, immigration:eta.submit`}
        title="API keys and agents"
        description="Each agent gets its own identity. Keys can only use the access the government granted you."
        action={
          <a href="#create" className={buttonVariants()}>
            Create agent key
          </a>
        }
      />

      {created && (
        <section aria-label="New key" className="flex flex-col gap-3 border-y py-4">
          <Tag>New key created · copy the secret now, it will not be shown again</Tag>
          <div className="flex flex-wrap items-end gap-x-8 gap-y-3">
            <div className="flex flex-col gap-1">
              <span className="text-[13px] text-muted-foreground">Client ID</span>
              <span className="font-mono text-sm text-foreground">{created.clientId}</span>
            </div>
            <div className="flex min-w-0 flex-col gap-1">
              <span className="text-[13px] text-muted-foreground">Client secret</span>
              <span className="font-mono text-sm break-all text-foreground">{created.secret}</span>
            </div>
            <div className="flex gap-2">
              <Button variant="outline" size="sm" onClick={copySecret}>
                {copied ? "Copied" : "Copy secret"}
              </Button>
              <Button variant="ghost" size="sm" onClick={() => setCreated(null)}>
                Done
              </Button>
            </div>
          </div>
        </section>
      )}

      <section aria-label="Agent keys" className="flex flex-col gap-2.5">
        <Eyebrow>Agent keys</Eyebrow>
        <Table className="min-w-[820px]">
          <TableHeader>
            <TableRow>
              <TableHead>Name</TableHead>
              <TableHead>Client ID</TableHead>
              <TableHead>Access</TableHead>
              <TableHead>Expires</TableHead>
              <TableHead>Last used</TableHead>
              <TableHead>Actions</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {keys.map((key) => (
              <TableRow key={key.clientId}>
                <TableCell className="text-foreground">{key.name}</TableCell>
                <TableCell className="font-mono">{key.clientId}</TableCell>
                <TableCell className="font-mono">{key.access}</TableCell>
                <TableCell>{key.expires}</TableCell>
                <TableCell>{key.lastUsed}</TableCell>
                <TableCell>
                  {key.revoked ? (
                    <span className="text-destructive">Revoked</span>
                  ) : (
                    <span className="flex items-center gap-2">
                      <Button variant="link" onClick={() => rotate(key.clientId)}>
                        Rotate
                      </Button>
                      ·
                      <Button
                        variant="link"
                        className="text-destructive"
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
        <Note>
          Keys get short-lived tokens from the government identity server. Booking still needs each
          guest's consent.
        </Note>
      </section>

      <div className="grid gap-10 lg:grid-cols-2">
        <section id="create" aria-label="Create agent key">
          <form onSubmit={createKey} className="flex flex-col gap-4">
            <Eyebrow>Create agent key</Eyebrow>
            <Field
              id="key-name"
              label="Name"
              placeholder="e.g. Booking agent"
              value={name}
              onChange={(event) => setName(event.target.value)}
            />
            <fieldset className="flex flex-col gap-1">
              <legend className="pb-1.5 text-[13px] text-muted-foreground">
                Access (only what you were granted)
              </legend>
              {grantedScopes.map((scope) => (
                <label
                  key={scope}
                  className="flex min-h-11 items-center gap-3 font-mono text-[13px] text-foreground"
                >
                  <Checkbox
                    checked={scopes.includes(scope)}
                    onCheckedChange={(checked) =>
                      setScopes(
                        checked ? [...scopes, scope] : scopes.filter((item) => item !== scope),
                      )
                    }
                  />
                  {scope}
                </label>
              ))}
            </fieldset>
            <div className="grid gap-4 sm:grid-cols-2">
              <div className="flex flex-col gap-1.5">
                <Label htmlFor="key-expiry">Expires after</Label>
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
              </div>
              <Field
                id="key-ips"
                label="Allowed IP addresses (optional)"
                placeholder="203.0.113.0/24"
                className="font-mono"
              />
            </div>
            <Button type="submit" className="self-start" disabled={scopes.length === 0}>
              Create key
            </Button>
          </form>
        </section>

        <section aria-label="Webhooks and agent card" className="flex flex-col">
          <SectionHeading>Updates from the government</SectionHeading>
          {webhook.map((item) => (
            <div key={item.label} className="flex flex-col gap-1 border-b py-3">
              <span className="text-[13px] text-muted-foreground">{item.label}</span>
              <span
                className={
                  item.mono ? "font-mono text-[13px] break-all text-foreground" : "text-foreground"
                }
              >
                {item.value}
              </span>
            </div>
          ))}
          <div className="flex flex-col gap-1 border-b py-3">
            <span className="text-[13px] text-muted-foreground">
              Your agent card (for government questions)
            </span>
            <span className="font-mono text-[13px] break-all text-foreground">
              https://concierge.cinnamon.demo/.well-known/agent-card.json
            </span>
            <span className="text-[13px] font-semibold text-primary">
              Verified · answers proof of accommodation
            </span>
          </div>
          <div className="flex flex-wrap items-center justify-between gap-3 py-3">
            <span>
              {testSent
                ? "Test event delivered · 21 of 21 succeeded"
                : "Last 20 deliveries: 20 succeeded"}
            </span>
            <Button variant="outline" size="sm" onClick={() => setTestSent(true)}>
              Send test event
            </Button>
          </div>
        </section>
      </div>

      <section aria-label="Key activity" className="flex flex-col">
        <SectionHeading>Key activity</SectionHeading>
        {activity.map((entry) => (
          <div
            key={`${entry.time}-${entry.event}`}
            className="flex flex-wrap gap-x-6 gap-y-1 border-b py-3"
          >
            <span className="min-w-28 font-mono text-[13px] text-muted-foreground">
              {entry.time}
            </span>
            <span>{entry.event}</span>
          </div>
        ))}
      </section>
    </PartnerPortal>
  );
}
