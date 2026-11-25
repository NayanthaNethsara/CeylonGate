import Link from "next/link";
import {
  Activity,
  ArrowRight,
  Banknote,
  ChevronRight,
  Compass,
  Cpu,
  Database,
  ExternalLink,
  Globe,
  Languages,
  Lock,
  MessageSquare,
  Radio,
  ShieldCheck,
  Sparkles,
  TrainFront,
  Trees,
} from "lucide-react";
import { LandingAuthActions } from "@/components/LandingAuthActions";
import { LiveMeshShowcase } from "@/components/LiveMeshShowcase";
import { StatusBadge } from "@/components/ui";

const B2B_CONCIERGE_URL = process.env.NEXT_PUBLIC_CINNAMON_CONCIERGE_URL ?? "http://localhost:3001";

const NAV_LINKS = [
  { href: "#vision", label: "Vision" },
  { href: "#architecture", label: "Architecture" },
  { href: "#ministries", label: "Ministries" },
  { href: "#governance", label: "Governance" },
  { href: "#economics", label: "Economics" },
] as const;

const VISION_PILLARS = [
  {
    title: "Zero-IT Operational Truth",
    tag: "Live State",
    icon: Radio,
    description:
      "Park wardens and ministry officers publish closures or schedule shifts in plain language. Every connected AI agent adapts routes the instant rules change.",
  },
  {
    title: "Free Trilingual Citizen Access",
    tag: "LKR 0 Public Tier",
    icon: Languages,
    description:
      "Citizens speak or type in Sinhala, Tamil, or English and pre-check Grama Niladhari or supporting documents by photo before making an office trip.",
  },
  {
    title: "Self-Sustaining B2B Economics",
    tag: "LKR 50 Metered",
    icon: Banknote,
    description:
      "Licensed hotels, travel studios, and partner apps pay LKR 50 per verified commercial booking, sustainably cross-subsidizing zero-fee citizen assistance.",
  },
] as const;

const ARCHITECTURE_ZONES = [
  {
    name: "Sovereign Gov Zone",
    network: "gov-net · postgres-gov",
    badge: "State Owned",
    tone: "accent" as const,
    icon: ShieldCheck,
    items: [
      "Gov MCP Gateway (:8000) verifying RS256 JWKS and scopes",
      "Sovereign Gov Agents (:8001) for Officer, Citizen, and Immigration",
      "Department tables for Wildlife, Railways, Immigration, and PDPA audit logs",
    ],
  },
  {
    name: "Governed Edge Bridge",
    network: "edge-net · HTTP Boundary",
    badge: "Protocol Gate",
    tone: "success" as const,
    icon: Lock,
    items: [
      "/mcp/public exposes live state resources and consented bookings",
      "/a2a/immigration negotiates ETA policy without leaking internal rows",
      "Dual-identity attribution logs both tourist subject and partner client",
    ],
  },
  {
    name: "External B2B Zone",
    network: "b2b-net · postgres-b2b",
    badge: "Zero DB Access",
    tone: "neutral" as const,
    icon: Compass,
    items: [
      "Independent partner concierges such as Cinnamon Life (:3001 / :8002)",
      "Holds only partner ADK conversation state in an isolated Postgres store",
      "Blocked from internal MCP tools, ministry tables, and officer endpoints",
    ],
  },
] as const;

const EXPOSURE_MATRIX = [
  {
    domain: "Wildlife Status (Yala-1, Yala-2, Yala-5)",
    exposure: "Public Read",
    protocol: "MCP Resource (gov://wildlife/yala/status)",
    endpoint: "/mcp/public/",
    metering: "LKR 0",
  },
  {
    domain: "Railways Availability (Kandy-Ella)",
    exposure: "Public Read",
    protocol: "MCP Tool (search_train_schedules)",
    endpoint: "/mcp/public/",
    metering: "LKR 0",
  },
  {
    domain: "Wildlife Permits & Train Bookings",
    exposure: "Consented Write",
    protocol: "MCP Tools (issue_wildlife_permit, book_train_seat)",
    endpoint: "/mcp/public/",
    metering: "LKR 50 (B2B) / LKR 0 (Citizen)",
  },
  {
    domain: "Officer State Directives",
    exposure: "Sovereign Internal",
    protocol: "MCP Tool (update_park_block_status)",
    endpoint: "/mcp/internal/",
    metering: "LKR 0",
  },
  {
    domain: "Immigration ETA Verification",
    exposure: "Opaque Policy",
    protocol: "A2A JSON-RPC -> Sovereign Agent -> check_eta_status",
    endpoint: "/a2a/immigration",
    metering: "LKR 0",
  },
] as const;

const WORKSPACE_CARDS = [
  {
    title: "Officer Command",
    subtitle: "Department of Wildlife & Railways",
    href: "/portal?tab=officer",
    external: false,
    icon: Trees,
    cta: "Open Officer Console",
    description:
      "Issue plain-language park block directives and monitor live Yala openings alongside Kandy-Ella railway seat inventory.",
  },
  {
    title: "Citizen Voice & Document Assistant",
    subtitle: "Sinhala · Tamil · English (LKR 0)",
    href: "/portal?tab=citizen",
    external: false,
    icon: MessageSquare,
    cta: "Launch Citizen Assistant",
    description:
      "Speak in your preferred language or upload a document photo for instant completeness checks backed by live ministry data.",
  },
  {
    title: "PDPA Oversight & Revenue Ledger",
    subtitle: "Compliance & Commercial Metering",
    href: "/portal?tab=oversight",
    external: false,
    icon: Activity,
    cta: "Inspect Audit Ledger",
    description:
      "Verify real-time dual-identity audit trails, export sanitized CSV logs, and review issued permits, train PNRs, and LKR revenue.",
  },
  {
    title: "Cinnamon Life B2B Concierge",
    subtitle: "External Partner Studio (:3001)",
    href: B2B_CONCIERGE_URL,
    external: true,
    icon: TrainFront,
    cta: "Open Partner Studio",
    description:
      "Experience an external hospitality concierge checking ETA eligibility over A2A, adapting to Yala-1 closures, and executing metered bookings.",
  },
] as const;

const GOVERNANCE_CONTROLS = [
  {
    title: "WSO2 OAuth 2.1 + PKCE & Dual-Identity",
    icon: ShieldCheck,
    description:
      "Scoped consent tokens carry both the citizen or tourist sub and partner attribution (act.sub or registered client_id), with instant partner revocation.",
  },
  {
    title: "Sri Lanka PDPA Alignment (2027)",
    icon: Lock,
    description:
      "Passport and citizen identifiers are hashed with SHA-256 before persistence, agent traces mask sensitive IDs, and every access writes to pdpa_audit_logs.",
  },
  {
    title: "Anti-Scalping Seat Protection",
    icon: Database,
    description:
      "Atomic conditional SQL seat decrements prevent overselling, while sliding-window rate limits per actor and passenger hash block inventory hoarding.",
  },
  {
    title: "Sovereign AI Portability",
    icon: Cpu,
    description:
      "Built on Google ADK with single-env switching between Gemini API and self-hosted Gemma via OpenAI-compatible endpoints inside Colombo infrastructure.",
  },
] as const;

export default function HomePage() {
  return (
    <div className="flex min-h-screen flex-col">
      <header className="sticky-nav-shell">
        <div className="sticky-nav-bar">
          <div className="mx-auto flex w-full max-w-6xl items-center justify-between gap-4 px-6 py-3.5">
            <Link href="/" className="flex items-center gap-3">
              <span className="inline-flex h-9 w-9 items-center justify-center rounded-xl border border-accent/25 bg-accent-soft text-accent shadow-2xs">
                <ShieldCheck aria-hidden="true" className="h-5 w-5" />
              </span>
              <div className="flex items-center gap-2.5">
                <span className="text-base font-semibold tracking-tight text-foreground">
                  CeylonGate
                </span>
                <span className="hidden rounded-full border border-border bg-surface-elevated px-2 py-0.5 font-mono text-[10px] font-medium uppercase tracking-wider text-muted-foreground sm:inline-flex">
                  LKA · DPI
                </span>
              </div>
            </Link>

            <nav aria-label="Primary sections" className="hidden items-center gap-6 md:flex">
              {NAV_LINKS.map((item) => (
                <a
                  key={item.href}
                  href={item.href}
                  className="text-sm font-medium text-muted-foreground transition-colors hover:text-foreground"
                >
                  {item.label}
                </a>
              ))}
            </nav>

            <LandingAuthActions />
          </div>
        </div>
      </header>

      <main className="flex-1">
        <section className="mx-auto w-full max-w-6xl px-6 pb-16 pt-12 sm:pt-16 lg:pb-24 lg:pt-20">
          <div className="grid items-center gap-10 lg:grid-cols-12 lg:gap-12">
            <div className="space-y-6 lg:col-span-7">
              <div className="inline-flex flex-wrap items-center gap-2 rounded-full border border-border bg-glass-surface px-3.5 py-1.5 text-xs font-medium text-foreground backdrop-blur-md">
                <Sparkles aria-hidden="true" className="h-3.5 w-3.5 text-accent" />
                <span>Sovereign Digital Public Infrastructure · ශ්‍රී ලංකා · இலங்கை</span>
              </div>

              <h1 className="font-display text-4xl leading-[1.06] tracking-tight text-foreground sm:text-5xl lg:text-6xl">
                An Agent-Ready Public Service Layer for Sri Lanka.
              </h1>

              <p className="max-w-2xl text-base leading-relaxed text-muted-foreground sm:text-lg">
                CeylonGate unifies Sri Lankan ministries — Wildlife, Railways, and Immigration —
                behind a governed MCP gateway and opaque A2A policy boundary, empowering trilingual
                citizens at zero fee while metering licensed commercial travel partners.
              </p>

              <div className="flex flex-wrap items-center gap-3 pt-1">
                <Link
                  href="/portal"
                  className="inline-flex items-center gap-2 rounded-xl bg-accent px-5 py-3 text-sm font-medium text-accent-foreground shadow-xs transition-opacity hover:opacity-90"
                >
                  <span>Open Sovereign Console</span>
                  <ArrowRight aria-hidden="true" className="h-4 w-4" />
                </Link>
                <Link
                  href="/portal?tab=citizen"
                  className="inline-flex items-center gap-2 rounded-xl border border-border bg-surface px-5 py-3 text-sm font-medium text-foreground transition-colors hover:bg-surface-elevated"
                >
                  <span>Citizen Assistant (LKR 0)</span>
                </Link>
                <a
                  href={B2B_CONCIERGE_URL}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-1.5 rounded-xl border border-border bg-background/70 px-4 py-3 text-sm font-medium text-muted-foreground transition-colors hover:bg-surface-elevated hover:text-foreground"
                >
                  <span>External Partner Demo</span>
                  <ExternalLink aria-hidden="true" className="h-3.5 w-3.5" />
                </a>
              </div>

              <div className="grid max-w-xl grid-cols-3 gap-3 border-t border-border pt-6">
                <div>
                  <p className="font-mono text-lg font-semibold text-foreground">MCP + A2A</p>
                  <p className="text-xs text-muted-foreground">Hybrid protocol fabric</p>
                </div>
                <div>
                  <p className="font-mono text-lg font-semibold text-success">LKR 0</p>
                  <p className="text-xs text-muted-foreground">Trilingual citizen tier</p>
                </div>
                <div>
                  <p className="font-mono text-lg font-semibold text-accent">LKR 50</p>
                  <p className="text-xs text-muted-foreground">Metered B2B write fee</p>
                </div>
              </div>
            </div>

            <div className="lg:col-span-5">
              <LiveMeshShowcase />
            </div>
          </div>
        </section>

        <section id="vision" className="border-t border-border bg-surface/50 py-16 lg:py-20">
          <div className="mx-auto w-full max-w-6xl px-6">
            <div className="max-w-2xl">
              <p className="font-mono text-xs font-medium uppercase tracking-wider text-accent">
                Why CeylonGate
              </p>
              <h2 className="font-display mt-2 text-3xl tracking-tight text-foreground sm:text-4xl">
                Built beyond static portals and disconnected counters.
              </h2>
              <p className="mt-3 text-sm leading-relaxed text-muted-foreground sm:text-base">
                Inspired by national digital public infrastructure such as LankaPay, CeylonGate
                turns live ministry rules into structured capabilities without surrendering data
                sovereignty.
              </p>
            </div>

            <div className="mt-10 grid gap-5 md:grid-cols-3">
              {VISION_PILLARS.map((pillar) => {
                const Icon = pillar.icon;
                return (
                  <article
                    key={pillar.title}
                    className="flex flex-col justify-between gap-4 rounded-2xl border border-border bg-glass-surface p-6 shadow-xs backdrop-blur-sm"
                  >
                    <div>
                      <div className="flex items-center justify-between gap-2">
                        <span className="inline-flex h-10 w-10 items-center justify-center rounded-xl border border-accent/20 bg-accent-soft text-accent">
                          <Icon aria-hidden="true" className="h-5 w-5" />
                        </span>
                        <StatusBadge tone="neutral">{pillar.tag}</StatusBadge>
                      </div>
                      <h3 className="mt-4 text-base font-semibold text-foreground">
                        {pillar.title}
                      </h3>
                      <p className="mt-2 text-sm leading-relaxed text-muted-foreground">
                        {pillar.description}
                      </p>
                    </div>
                  </article>
                );
              })}
            </div>
          </div>
        </section>

        <section id="architecture" className="border-t border-border py-16 lg:py-20">
          <div className="mx-auto w-full max-w-6xl space-y-10 px-6">
            <div className="max-w-2xl">
              <p className="font-mono text-xs font-medium uppercase tracking-wider text-accent">
                Hybrid Architecture
              </p>
              <h2 className="font-display mt-2 text-3xl tracking-tight text-foreground sm:text-4xl">
                Strict isolation across network, database, and protocol boundaries.
              </h2>
              <p className="mt-3 text-sm leading-relaxed text-muted-foreground sm:text-base">
                Deterministic public reads and metered bookings flow through MCP, while sensitive
                immigration policy checks stay opaque behind the sovereign A2A agent.
              </p>
            </div>

            <div className="grid gap-5 lg:grid-cols-3">
              {ARCHITECTURE_ZONES.map((zone) => {
                const Icon = zone.icon;
                return (
                  <section
                    key={zone.name}
                    className="rounded-2xl border border-border bg-surface p-6 shadow-xs"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="inline-flex h-9 w-9 items-center justify-center rounded-xl border border-accent/20 bg-accent-soft text-accent">
                        <Icon aria-hidden="true" className="h-4 w-4" />
                      </span>
                      <StatusBadge tone={zone.tone}>{zone.badge}</StatusBadge>
                    </div>
                    <h3 className="mt-4 text-base font-semibold text-foreground">{zone.name}</h3>
                    <p className="mt-0.5 font-mono text-xs text-muted-foreground">{zone.network}</p>
                    <ul className="mt-4 space-y-2.5 text-sm text-muted-foreground">
                      {zone.items.map((item) => (
                        <li key={item} className="flex items-start gap-2">
                          <span
                            aria-hidden="true"
                            className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-accent"
                          />
                          <span>{item}</span>
                        </li>
                      ))}
                    </ul>
                  </section>
                );
              })}
            </div>

            <details className="group overflow-hidden rounded-2xl border border-border bg-surface shadow-xs">
              <summary className="flex cursor-pointer list-none items-center justify-between gap-3 px-5 py-4 text-sm font-semibold text-foreground transition-colors hover:bg-surface-elevated/60 [&::-webkit-details-marker]:hidden">
                <span>Inspect technical protocol matrix (MCP + A2A)</span>
                <ChevronRight
                  aria-hidden="true"
                  className="h-4 w-4 shrink-0 text-muted-foreground transition-transform group-open:rotate-90"
                />
              </summary>
              <div
                tabIndex={0}
                role="region"
                aria-label="Hybrid Exposure Matrix (MCP + A2A)"
                className="table-wrapper border-t border-border"
              >
                <table className="w-full border-collapse text-left text-sm">
                  <caption className="sr-only">
                    Ministry endpoints, protocols, and commercial metering
                  </caption>
                  <thead>
                    <tr className="border-b border-border text-xs uppercase tracking-wide text-muted-foreground">
                      <th scope="col" className="px-5 py-3 font-medium">
                        Domain
                      </th>
                      <th scope="col" className="px-5 py-3 font-medium">
                        Exposure
                      </th>
                      <th scope="col" className="px-5 py-3 font-medium">
                        Protocol
                      </th>
                      <th scope="col" className="px-5 py-3 font-medium">
                        Endpoint
                      </th>
                      <th scope="col" className="px-5 py-3 font-medium">
                        Metering
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    {EXPOSURE_MATRIX.map((row) => (
                      <tr
                        key={row.domain}
                        className="border-b border-border bg-background transition-colors last:border-b-0 hover:bg-surface-elevated/60"
                      >
                        <th
                          scope="row"
                          className="px-5 py-3.5 text-xs font-semibold text-foreground"
                        >
                          {row.domain}
                        </th>
                        <td className="px-5 py-3.5 text-xs text-muted-foreground">
                          {row.exposure}
                        </td>
                        <td className="px-5 py-3.5 font-mono text-xs text-foreground">
                          {row.protocol}
                        </td>
                        <td className="px-5 py-3.5 font-mono text-xs text-accent">
                          {row.endpoint}
                        </td>
                        <td className="px-5 py-3.5 font-mono text-xs font-medium text-foreground">
                          {row.metering}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </details>
          </div>
        </section>

        <section id="ministries" className="border-t border-border bg-surface/50 py-16 lg:py-20">
          <div className="mx-auto w-full max-w-6xl px-6">
            <div className="max-w-2xl">
              <p className="font-mono text-xs font-medium uppercase tracking-wider text-accent">
                Connected Ministries & Studios
              </p>
              <h2 className="font-display mt-2 text-3xl tracking-tight text-foreground sm:text-4xl">
                Four focused workspaces, one continuous Sri Lankan DPI loop.
              </h2>
            </div>

            <div className="mt-10 grid gap-5 md:grid-cols-2">
              {WORKSPACE_CARDS.map((card) => {
                const Icon = card.icon;
                return (
                  <article
                    key={card.title}
                    className="flex flex-col justify-between gap-5 rounded-2xl border border-border bg-surface p-6 shadow-xs transition-colors hover:border-border-strong"
                  >
                    <div>
                      <div className="flex items-start justify-between gap-3">
                        <span className="inline-flex h-10 w-10 items-center justify-center rounded-xl border border-accent/20 bg-accent-soft text-accent">
                          <Icon aria-hidden="true" className="h-5 w-5" />
                        </span>
                        <span className="font-mono text-[11px] uppercase tracking-wider text-muted-foreground">
                          {card.subtitle}
                        </span>
                      </div>
                      <h3 className="mt-4 text-lg font-semibold text-foreground">{card.title}</h3>
                      <p className="mt-2 text-sm leading-relaxed text-muted-foreground">
                        {card.description}
                      </p>
                    </div>

                    {card.external ? (
                      <a
                        href={card.href}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="inline-flex items-center gap-1.5 self-start rounded-xl border border-border bg-background px-4 py-2 text-xs font-medium text-foreground transition-colors hover:bg-surface-elevated"
                      >
                        <span>{card.cta}</span>
                        <ExternalLink aria-hidden="true" className="h-3.5 w-3.5" />
                      </a>
                    ) : (
                      <Link
                        href={card.href}
                        className="inline-flex items-center gap-1.5 self-start rounded-xl bg-accent px-4 py-2 text-xs font-medium text-accent-foreground shadow-2xs transition-opacity hover:opacity-90"
                      >
                        <span>{card.cta}</span>
                        <ArrowRight aria-hidden="true" className="h-3.5 w-3.5" />
                      </Link>
                    )}
                  </article>
                );
              })}
            </div>
          </div>
        </section>

        <section id="governance" className="border-t border-border py-16 lg:py-20">
          <div className="mx-auto w-full max-w-6xl px-6">
            <div className="max-w-2xl">
              <p className="font-mono text-xs font-medium uppercase tracking-wider text-accent">
                Trust, PDPA 2027 & Sovereignty
              </p>
              <h2 className="font-display mt-2 text-3xl tracking-tight text-foreground sm:text-4xl">
                Cryptographic consent, immutable auditability, and model portability.
              </h2>
            </div>

            <div className="mt-10 grid gap-5 sm:grid-cols-2">
              {GOVERNANCE_CONTROLS.map((control) => {
                const Icon = control.icon;
                return (
                  <article
                    key={control.title}
                    className="rounded-2xl border border-border bg-glass-surface p-6 shadow-xs backdrop-blur-sm"
                  >
                    <span className="inline-flex h-9 w-9 items-center justify-center rounded-xl border border-accent/20 bg-accent-soft text-accent">
                      <Icon aria-hidden="true" className="h-4 w-4" />
                    </span>
                    <h3 className="mt-4 text-base font-semibold text-foreground">
                      {control.title}
                    </h3>
                    <p className="mt-2 text-sm leading-relaxed text-muted-foreground">
                      {control.description}
                    </p>
                  </article>
                );
              })}
            </div>
          </div>
        </section>

        <section id="economics" className="border-t border-border bg-surface/50 py-16 lg:py-20">
          <div className="mx-auto w-full max-w-6xl px-6">
            <div className="rounded-3xl border border-border bg-surface p-8 shadow-sm lg:p-10">
              <div className="grid gap-8 lg:grid-cols-12 lg:items-center">
                <div className="space-y-3 lg:col-span-6">
                  <p className="font-mono text-xs font-medium uppercase tracking-wider text-accent">
                    Cross-Subsidy Model
                  </p>
                  <h2 className="font-display text-3xl tracking-tight text-foreground sm:text-4xl">
                    Commercial travel revenue funds universal citizen access.
                  </h2>
                  <p className="text-sm leading-relaxed text-muted-foreground sm:text-base">
                    Every transaction on the MCP gateway computes metering dynamically from the
                    caller&apos;s WSO2 token attribution.
                  </p>
                  <div className="pt-2">
                    <Link
                      href="/portal?tab=oversight"
                      className="inline-flex items-center gap-2 rounded-xl bg-accent px-5 py-2.5 text-sm font-medium text-accent-foreground shadow-xs transition-opacity hover:opacity-90"
                    >
                      <span>View Live Revenue Ledger</span>
                      <ArrowRight aria-hidden="true" className="h-4 w-4" />
                    </Link>
                  </div>
                </div>

                <div className="grid gap-4 sm:grid-cols-2 lg:col-span-6">
                  <div className="rounded-2xl border border-accent/25 bg-accent-soft p-5">
                    <p className="font-mono text-xs font-medium uppercase tracking-wider text-accent">
                      Commercial B2B Tier
                    </p>
                    <p className="mt-2 font-mono text-3xl font-semibold text-foreground">LKR 50</p>
                    <p className="mt-1 text-xs text-muted-foreground">
                      Per verified delegated booking or permit (railways & wildlife)
                    </p>
                  </div>
                  <div className="rounded-2xl border border-success/25 bg-success-soft p-5">
                    <p className="font-mono text-xs font-medium uppercase tracking-wider text-success">
                      Public Citizen Tier
                    </p>
                    <p className="mt-2 font-mono text-3xl font-semibold text-foreground">LKR 0</p>
                    <p className="mt-1 text-xs text-muted-foreground">
                      Sinhala, Tamil, & English assistant, document checks, and officer updates
                    </p>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </section>
      </main>

      <footer className="border-t border-border bg-surface/80 py-10">
        <div className="mx-auto flex w-full max-w-6xl flex-col justify-between gap-6 px-6 sm:flex-row sm:items-center">
          <div className="flex items-center gap-3">
            <span className="inline-flex h-8 w-8 items-center justify-center rounded-lg border border-accent/20 bg-accent-soft text-accent">
              <Globe aria-hidden="true" className="h-4 w-4" />
            </span>
            <div>
              <p className="text-sm font-semibold text-foreground">CeylonGate Sovereign DPI</p>
              <p className="text-xs text-muted-foreground">
                Google DevFest Sri Lanka 2026 — Track 1: Government Digitalisation
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-4 text-xs font-medium text-muted-foreground">
            <Link href="/portal?tab=officer" className="transition-colors hover:text-foreground">
              Officer Command
            </Link>
            <Link href="/portal?tab=citizen" className="transition-colors hover:text-foreground">
              Citizen Assistant
            </Link>
            <Link href="/portal?tab=oversight" className="transition-colors hover:text-foreground">
              Oversight Ledger
            </Link>
            <a
              href={B2B_CONCIERGE_URL}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1 transition-colors hover:text-foreground"
            >
              <span>B2B Concierge</span>
              <ExternalLink aria-hidden="true" className="h-3 w-3" />
            </a>
          </div>
        </div>
      </footer>
    </div>
  );
}
