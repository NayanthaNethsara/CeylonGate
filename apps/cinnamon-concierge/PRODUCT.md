# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

Hackathon judges and demo viewers, watching the app live on a projector or screen-share
while a presenter plays a hotel guest. They need to grasp within seconds what the concierge
does and see that every government booking is consent-gated. Guests on phones are a real
secondary context: the same flows must work at mobile widths.

## Product Purpose

Cinnamon Life Concierge is the sample partner app in the CeylonGate project. A hotel guest
plans a Sri Lanka trip in conversation (hotel stay, scenic rail seats, Yala safari permits,
fleet transfers and ETAs for each traveller), and the hotel's agent fulfils it by calling
CeylonGate's public MCP tools and A2A agent, exactly as a real partner would. Success in a
demo: a viewer sees a plan come together, sees the guest approve consent on CeylonGate, and
sees bookings and ETA status come back live.

## Positioning

A private business acting for a citizen or visitor only through the government's governed
public surface, with explicit consent and a visible, verifiable trace of every call. The
concierge is the proof that the platform works for partners.

## Operating Context

- Runs locally on port 3001 (`make dev-cinnamon`) beside the hotel agent (`make dev-hotel-agent`, :8100) and the CeylonGate web app (:3000), where consent is approved.
- Routes: Concierge chat (`/`), Book a ride (`/fleet`), My rides (`/fleet/rides`, `/fleet/rides/:rideId`), Live feed of government events (`/fleet/feed`).
- Sign-in through the government identity server, or a demo guest (Anna Müller) when it is not configured.
- Demo partner, outside government; ministry systems are sandboxed.

## Capabilities and Constraints

- Chat with the concierge; the reply carries a proposed plan, a consent request, bookings, ETA tasks and a protocol trace (A2A, MCP tool, MCP resource, fleet, government event).
- Consent is approved on CeylonGate, then the guest completes bookings here; ETA tasks are polled live.
- Fleet rides are timed from live train and park status and re-planned on government events.
- UI work must not change behaviour, API calls, auth or the backend.

## Brand Commitments

- The name "Cinnamon Life Concierge" is binding. Colours, type and visual language are open; the earlier cinnamon-coloured template is not binding.
- User-supplied inspiration: the chat UIs of `NayanthaNethsara/kapruka-agent` and `NayanthaNethsara/eitri-forge`.

## Evidence on Hand

- No photography, logo artwork or testimonials exist for this app. Do not fabricate guests, reviews or partner claims.
- Real demo content: the starter prompts (Müller family 5-day trip, Yala park status, Kandy to Ella trains) and fleet presets.

## Product Principles

1. Legibility at a distance beats density: a judge across the room must read the state.
2. Consent and provenance are the story; never hide the trace or the approval step.
3. The conversation leads; supporting panels appear when there is something to show.
4. Honest states: offline, signed-out and empty states say exactly what is true.

## Accessibility & Inclusion

WCAG 2.2 AA (contrast, visible focus, keyboard operation, reduced motion). Mobile widths
down to 320px must work without horizontal scrolling.
