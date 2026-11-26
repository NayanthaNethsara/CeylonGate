# CeylonGate — Concept and System Behaviour

**DevFest Sri Lanka 2026 · Track 1: Government Digitalisation**

> Version 2: web apps only, one sign-in, staff and policy administration, partner API keys, group permits. See section 18.

CeylonGate is a governed national layer that lets government services be used safely by AI agents. Private companies combine several government services with their own services to build new products. Government officers stay in control of every decision that needs judgment. Citizens get the same services free, in Sinhala and Tamil.

---

## 1. Competition context

| Item | Detail |
|---|---|
| Format | Building competition. Working end-to-end prototype, at least one Google AI product at the core, public repository, demo video of 3 minutes or less, written submission. |
| Dates | Team lock 5 Dec · Submission 10 Dec, 11:59 PM · Finalists 21 Dec · Presentations 3 Jan |
| Judging | Impact and fit 25% · Google AI and technical depth 25% · Innovation 20% · Working prototype 15% · Presentation 10% · Responsible AI and next steps 5% |
| Track 1 criteria | Save citizens time, trips or confusion · work for everyone, including Sinhala and Tamil speakers and non-tech-savvy users · realistically adoptable by a public office · handle personal data carefully |

---

## 2. The problem

| Who | Today |
|---|---|
| Citizens | Need several offices, websites and trips to complete one goal. Most services are only in English or need in-person visits. |
| Government | Officers spend time on routine queries. Offices have no view of demand ahead of time. Digital portals cost money to maintain and earn nothing. |
| Private companies | Cannot offer complete products that include government services. A hotel can book rooms but cannot arrange a visa, a train seat or a park permit for its guest. |

Simple chatbots that run single commands ("book a train ticket") do not solve this. Real goals need several steps across several services, and they break when the real world changes, for example a sudden park closure.

---

## 3. The concept: government as a platform

Digitising government is not only about citizen portals. It is about giving every other sector a safe foundation to build on.

CeylonGate sits on top of existing ministry systems. It does not replace them. It exposes each service in the right way for its sensitivity, enforces consent and rules on every call, and records everything.

### Three-way value

| Who | What they get |
|---|---|
| Private sector | Can sell complete products (stay + visa + train + safari) inside their own apps, without manual legwork. |
| Government management | Fee revenue from partners, live demand signals for planning, fewer routine queries, officers focused on cases that need judgment, and full oversight of who used what. |
| Citizens | Free access to the same services in Sinhala and Tamil, a protected local seat quota, and live information shared with everyone. Partner fees fund the free tier. |

---

## 4. System boundary

```mermaid
flowchart TB
    subgraph OUT[Outside government]
        H[Hotel concierge agent<br/>Cinnamon Life]
    end
    subgraph GOV[Inside government - state owned]
        G[CeylonGate gateway<br/>identity, consent, limits, audit, metering]
        M[Public service tools<br/>MCP]
        S[Sovereign Government Agent<br/>A2A]
        UI[Government interfaces<br/>officers, citizens, oversight]
        W[(Wildlife)]
        R[(Railways)]
        I[(Immigration)]
    end
    H --> G
    G --> M
    G --> S
    UI --> G
    M --> W
    M --> R
    S --> I
```

| Inside government | Outside government |
|---|---|
| Three ministry services: Immigration (ETA), Railways (Kandy–Ella), Wildlife (Yala) | Private partners such as hotels, travel platforms, rideshare apps and banks |
| The CeylonGate gateway | Partners build and host their own assistants with any AI model they choose |
| The Sovereign Government Agent | Partners pay per verified transaction |
| Officer tools, the citizen assistant and the oversight dashboard | |

Partners never connect to ministry systems directly. Every call goes through the gateway.

---

## 5. How services are exposed

Not every service is exposed the same way. The rule is based on what the service needs.

| | Direct tools (MCP) | Delegated tasks (A2A) |
|---|---|---|
| Meaning | "Do it yourself." The partner's agent calls the tool. | "Hand it to us." The government takes responsibility for the outcome. |
| Used for | Live status and simple bookings | Sensitive or policy-heavy services |
| Speed | Instant | Minutes to days |
| Logic | Fixed rules and data | Judgment, documents, sometimes an officer |
| What the partner sees | The tool result | Only the final outcome, never internal tools, data or rules |
| Billing | Per call | On completion |
| In this project | Railways seats, Wildlife status and permits | Immigration ETA |

**Test:** if a public officer might ever need to look at it, it is an A2A task.

### Delegated task lifecycle (A2A)

| State | Meaning |
|---|---|
| Submitted | The partner hands over the task. The government returns a case ID and an expected decision time. |
| Working | The Sovereign Agent runs checks. The status message shows progress, for example "with immigration officer". |
| Input required | The government needs more information. It asks the partner's agent, which may answer by itself or ask its customer. |
| Completed | A signed outcome is sent back to the partner. |
| Rejected | The request is refused with a reason code. |

Updates reach the partner as they happen, so the partner does not need to keep asking.

---

## 6. Identity, consent and data protection

| Behaviour | How it works |
|---|---|
| Dual identity | Every call identifies both the partner (who is calling) and the person (on whose behalf). A call missing either is refused. |
| Scoped consent | The person approves a specific, single-purpose consent, for example "book Kandy–Ella train for 3 people on 14 Dec". The consent has a scope, a purpose, a limit and an expiry. The gateway refuses anything outside it. |
| Outcome only | For sensitive services, partners receive only the outcome (approved, rejected, booked, reference number). Records stay inside government. |
| Sovereign processing | Government-side AI runs on a self-hosted open model, so citizen and traveller personal data does not leave national infrastructure. Partners may use any commercial model on their own side. |
| Anti-scalping | Bookings are tied to a verified identity (passport or NIC). Each identity and each partner has limits. |
| Local quota | A share of train seats and park permits is kept for citizens. Partner agents cannot book from it. |
| Instant revocation | A government admin can switch off a partner. The next call from that partner fails. |
| Audit trail | Every action is written to an append-only log where each entry is linked to the previous one by a hash, so any change is detectable. The log stores hashed identifiers, not raw personal data. |
| Short retention | Uploaded documents and voice recordings are processed and then discarded. They are not stored. |

This follows the direction of Sri Lanka's Personal Data Protection Act, with core obligations taking effect on 1 January 2027.

---

## 7. Actors and roles

| Actor | Side | Role |
|---|---|---|
| Hotel concierge agent | Partner | Builds a complete trip for a guest using its own rooms plus three government services |
| Tourist family | Partner's customer | Gives the goal and approves consent |
| Citizen | Free tier | Uses the Sinhala or Tamil voice assistant for the same services |
| Sovereign Government Agent | Government | Handles delegated tasks and enforces policy internally |
| Platform admin | Government | Approves partners, grants scopes, sets limits, revokes access |
| Wildlife warden | Government | Publishes live park conditions |
| Immigration officer | Government | Decides flagged ETA cases |
| Railways supervisor | Government | Approves capacity changes |
| Auditor | Government | Reviews AI decisions, officer overrides and consent records |
| Department admin | Government | Manages staff in their department and proposes policy changes |
| Partner developer | Partner | Creates and rotates agent keys in the partner portal |

---

## 8. Human in the loop

AI prepares and recommends. People decide wherever a decision carries authority, accountability or real-world commitment.

| Human | Trigger | What the AI does | What the human decides | Recorded |
|---|---|---|---|---|
| Platform admin | A company applies to become a partner | Summarises the application and suggests scopes and limits | Approve, adjust scopes, reject, or later revoke | Admin ID, scopes granted, time |
| Wildlife warden | Field conditions change | Turns plain text such as "Close Block 1 for 3 days due to flooding; keep Block 5 open" into a structured change and shows what it understood | Confirm, edit or cancel before it goes live | Warden ID, the original text, the published change |
| Immigration officer | An ETA case is flagged by policy | Writes a case brief: what was flagged, the evidence, the relevant rule and a recommendation with reasons | Approve, reject, or request more information | Officer ID, AI recommendation, final decision, whether it was an override |
| Railways supervisor | Demand passes a threshold | Shows the demand trend and suggests adding a carriage | Approve or decline the capacity change | Supervisor ID, the suggestion, the decision |
| Auditor | Ongoing | Reports override rates, unusual partner behaviour and consent activity | Investigate, escalate, or ask the admin to revoke | Audit actions |
| Wildlife warden | A partner asks for a group permit, or a permit holder declines the alternative after a closure | Suggests a start time to spread traffic; prepares refunds that policy allows | Approve, counter-offer or reject; approve refunds | Warden ID, decision |
| Second admin | A policy or fee change is proposed | Nothing; this is a human rule | Approve or send back. Nobody approves their own change | Proposer, approver, effective date |

Routine cases that policy allows are completed automatically. Policy, not the AI model, decides which cases must reach a person.

---

## 9. Component behaviour

### 9.1 Gateway

Every external call goes through the same steps, in order:

| Step | Behaviour |
|---|---|
| 1. Verify partner | Is the partner registered, active and not revoked? |
| 2. Verify consent | Does a valid consent cover this exact action, for this person, within its limit and expiry? |
| 3. Check limits | Is the partner within its rate limit? Is the person within their identity limit? Is the local quota respected? |
| 4. Execute | Call the tool, or hand the task to the Sovereign Agent. |
| 5. Audit | Append the action to the hash-linked log. |
| 6. Meter | Record the fee for the partner (for example LKR 50 per verified transaction). Citizen calls are recorded at zero. |
| 7. Publish | Send the event to the live views. |

Any failed step stops the call and returns a clear reason, such as "consent expired" or "partner revoked".

### 9.2 Sovereign Government Agent

| Behaviour | Detail |
|---|---|
| Single front door | One agent handles all sensitive services. Partners see one public description of what it can do, not its internals. |
| Asks only what it needs | It requests specific missing information one item at a time and never reveals its rules. |
| Auto-completes routine cases | If every check passes and policy allows it, the case completes without an officer. |
| Escalates flagged cases | It builds a case brief and places the case in the officer's queue. |
| Returns signed outcomes | Every decision is signed by the government so partners can show it to their customers. |

### 9.3 Partner agent (hotel concierge)

| Behaviour | Detail |
|---|---|
| Plans toward a goal | Breaks "5 days, Colombo, Ella and Yala, ETAs for 3" into steps across its own system and three government services. |
| Reads live state first | Checks park and train status before booking. |
| Adapts | If something is closed or full, it finds the best alternative and explains the change to the guest. |
| Answers government questions itself | If the government asks for proof of accommodation, it answers from its own booking records without bothering the guest. |
| Asks for consent once | Shows the guest one clear consent screen covering exactly what will be booked. |

### 9.4 Officer tools

| Tool | Behaviour |
|---|---|
| Command Box | Officers type in plain language (Sinhala, Tamil or English). The system shows its interpretation. Nothing goes live until the officer confirms. |
| Workbench | A queue of cases needing a person. Each case opens with an AI brief and one-click actions: approve, reject, request information. |
| Supervisor view | Demand, backlog and suggested actions. The supervisor approves or declines. |

### 9.5 Citizen assistant

| Behaviour | Detail |
|---|---|
| Voice first | Citizens speak in Sinhala or Tamil through the browser microphone. Answers are shown and read aloud. |
| Same live truth | Uses the same services and the same live state as partners. |
| Free | No platform fee for citizens. |
| Local quota | Citizens can book from the protected local share. |
| Plain language | Short answers, one step at a time, with no technical terms. |

### 9.6 Oversight dashboard

Shows, live: partner traffic against free citizen traffic, revenue per partner and per service, the A2A case timeline, AI recommendations against officer decisions, the consent log (who approved what scope), the audit chain status, and a revoke switch for each partner.

---

## 10. End-to-end scenario

The scenario is told from the government side. The hotel is one consumer of the platform.

| # | Step | What the system does | Who benefits |
|---|---|---|---|
| 1 | Admin onboards Cinnamon Life | The admin reviews the application and grants scopes: train booking, park booking, ETA submission. Limits are set. | Government stays in control of who uses its services |
| 2 | Warden closes Block 1 | The warden types the closure. The Command Box shows its interpretation. The warden confirms and the state is live for everyone. | Field truth reaches the whole ecosystem at once |
| 3 | The hotel builds a package | A German family of three asks for 5 days: Colombo, the Kandy–Ella train, Yala, and ETAs. The hotel agent books its own rooms. | |
| 4 | ETA handover (A2A) | Two ETAs complete automatically. One is flagged because the name spelling differs from a previous visit record. | Routine cases need no officer time |
| 5 | Agent to agent | Immigration asks for proof of accommodation. The hotel agent answers from its own records. The guest is not involved. | Less friction for the traveller |
| 6 | Officer decides | The officer reads the brief: "same passport number, spelling difference only, previous visit compliant, recommend approve". The officer approves and the signed ETA goes back to the hotel. | Accountability stays with a person |
| 7 | Train and park (MCP) | The hotel agent books Kandy–Ella seats from the partner allocation. It sees Block 1 is closed and switches to Block 5 by itself. | The guest is not sent to a closed park |
| 8 | Consent and payment | The guest approves one scoped consent. The hotel collects payment. The government records fees for the hotel. | New revenue for the state |
| 9 | Citizen thread | A family in Galle asks by voice in Sinhala for the same train and park next weekend. They get seats from the local quota and are moved to Block 5 by the same closure. No fee. The plan is read aloud. | Citizens get the same service free |
| 10 | Supervisor adds capacity | Demand for the Kandy–Ella train in December passes the threshold. The AI suggests one more carriage. The supervisor approves. More seats are available to everyone. | Better planning from real demand |
| 11 | Oversight and revoke | The dashboard shows revenue, traffic, the case timeline, the override, and consent records. The admin revokes a test partner and its next call is refused. | Full transparency and control |

---

## 11. Revenue model

| Rule | Detail |
|---|---|
| Partners pay | A small metered fee per verified transaction or lookup, for example LKR 50. |
| Delegated tasks | Billed on completion, not on submission. |
| Citizens pay nothing | Citizen calls are logged at zero fee. |
| Purpose | Partner fees create recurring revenue and fund free Sinhala and Tamil services. |

---

## 12. Responsible AI

| Principle | How it shows |
|---|---|
| People decide | Officers confirm every published change and every flagged decision. |
| Measured trust | Override rates between AI recommendations and officer decisions are tracked and visible. |
| Data minimisation | Partners receive outcomes, not records. Documents and voice are not stored. |
| Sovereignty | Government-side AI runs on a self-hosted open model. |
| Fair access | The local quota and identity-bound bookings stop partners from crowding out citizens. |
| Explainability | The partner agent shows why it changed a plan. Case briefs show why the AI recommended an action. |
| Control | Instant partner revocation and a tamper-evident audit log. |
| Honesty | Ministry back ends are sandboxed in this prototype, and the demo says so. |

---

## 13. Fit to judging criteria

| Criterion | How CeylonGate meets it |
|---|---|
| Impact and fit (25%) | Saves trips and confusion for citizens and travellers. Adoptable because it sits on top of existing systems. Gives every sector a foundation. |
| Google AI and technical depth (25%) | Gemma as the sovereign model, Gemini for the partner agent, Agent Development Kit, MCP and A2A, Cloud Speech-to-Text and Gemini text-to-speech for Sinhala and Tamil. |
| Innovation (20%) | Government as an agent-ready platform. Hybrid exposure by sensitivity. Agent-to-agent cooperation across organisations with officers in the loop. |
| Working prototype (15%) | The full flow runs end to end against sandboxed ministry services. |
| Presentation (10%) | One continuous story told from the government side. |
| Responsible AI and next steps (5%) | Section 12 and section 15. |

---

## 14. Technology summary

| Area | Choice |
|---|---|
| Agent framework | Google Agent Development Kit (ADK) |
| Protocols | MCP for direct tools, A2A for delegated tasks |
| Government-side model | Gemma 4, self-hosted |
| Partner-side model | Gemini 3.8 Flash |
| Speech | Cloud Speech-to-Text (Sinhala, Tamil) and Gemini text-to-speech |
| Interface | One web app with views for admin, officers, partner, citizen and oversight |

---

## 15. Scope

| Real | Mocked | Out of scope |
|---|---|---|
| Gateway, consent and identity checks, limits, local quota, audit log, metering, revocation | Immigration, Railways and Wildlife back ends (simple data stores returning reference numbers) | Real seat maps, payment gateways, real visa issuance |
| MCP tools and A2A tasks | Pre-seeded demo profiles instead of sign-up | Phone, call centre and WhatsApp channels |
| Sovereign Agent behaviour and officer workflows | | Separate agents per ministry |
| Partner agent planning and adaptation | | Unrelated civic modules |
| Citizen voice assistant and oversight dashboard | | |

---

## 16. Future extensions

| Partner | Government services they would combine |
|---|---|
| Rideshare apps | Railways and bus timetables for first- and last-mile journeys |
| Banks | Identity verification and land records for faster loans |
| Insurers | Vehicle records and police reports for faster claims |
| Recruitment agencies | Foreign employment registration, police clearance and Grama Niladhari certificates |

Each new partner uses the same gateway and rules. Each new ministry joins by exposing its services as direct tools or delegated tasks, depending on sensitivity.

---

## 17. Glossary

| Term | Meaning |
|---|---|
| MCP | Model Context Protocol. A standard way for an AI agent to call tools directly. |
| A2A | Agent2Agent protocol. A standard way for one agent to hand a task to another agent and receive updates and an outcome. |
| ETA | Electronic Travel Authorisation for visitors to Sri Lanka. |
| Scope | The exact action a consent allows. |
| Local quota | The share of seats or permits kept for citizens. |
| Case brief | The AI-prepared summary an officer reads before deciding. |
| Override | When an officer's decision differs from the AI recommendation. |
| PDPA | Sri Lanka's Personal Data Protection Act. |

---

## 18. Version 2 additions

| Area | Behaviour |
|---|---|
| Web only | Every interface is a web app, desktop first and responsive. No native mobile app |
| One sign-in | Citizens use NIC and an SMS code; staff use email, password and an authenticator code; partner users sign in to the partner portal. All through the government identity server |
| Officer home | Each officer sees one inbox ("My work") with every item that needs them: flagged cases, group permits, refunds, closure reminders, capacity suggestions, policy approvals |
| Staff and roles | Admins invite staff, assign one role and office, and suspend accounts. Menus and the API both follow the role. Department admins manage only their department |
| Services and policies | A catalogue lists every service, how it is exposed (direct tools or delegated tasks), when a person must decide, and its fee. Each service has an on/off switch for outages. Rules such as the citizen quota, consent lifetime, limits, fees and ETA rule thresholds are changed only by proposal and a second person's approval, with an effective date |
| Partner API keys | Partners create one key per agent, choose a subset of their granted access, pick sandbox or production, set expiry and optional IP allow-list, and see the secret once. Keys can be rotated and revoked. Webhooks and the partner's agent card are managed here, with a test event and delivery log |
| Group safari permits | A new delegated service. A partner asks for many jeeps on one day; the warden approves, counter-offers a time, or rejects |
| Closure refunds | When a permit holder declines the offered alternative, a refund task goes to the warden, who can approve all in one step |
| Citizen data view | Citizens see who used their data and which partner consents they gave, and can withdraw them |
