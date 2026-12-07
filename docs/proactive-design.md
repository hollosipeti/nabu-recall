# Nabu Recall 4.0 — Proactive Intelligence

Baseline: stable 3.4.0. Development branch: alpha-4.0.0.

## Scope
Preserve the existing conversation, calendar and memory paths. Existing HA automations remain authoritative. Never poll all entities or automatically scan all calendars. No autonomous device control.

## Alpha foundation
Use a separate HA-side task registry, not a third semantic memory. Store only explicitly requested non-sensitive reminder text, opaque ID, trigger specification and lifecycle state. Use HA native time/state listeners in the next phase; no independent scheduler. No delivery in the foundation phase. No AI calls when listing or storing structured tasks. Default disabled; no calendar allowlist entries by default.

Interactive calendar access remains unchanged. Proactive calendar access is separately opt-in, with explicitly associated tasks only. Existing morning reports and calendar reminders are not duplicated.

## Lifecycle
Pending -> claimed -> completed, cancelled or expired. Before future delivery design crash recovery and distinguish attempted delivery from confirmed delivery; exactly-once external delivery cannot be guaranteed without idempotent downstream services.

## Isolation
Keep stable main and production memory unchanged. Alpha deployment requires isolated HA test instance or verified backup and rollback, and a separate test APP if memory integration is exercised. Do not copy household configuration into public source.

## Acceptance
Validate task inputs, persistence, duplicate IDs, cancellation, reload, disabled mode, failure handling and existing conversation/calendar regressions. Confirm actual HA satellite capabilities before enabling initiated conversation.


## Alpha.9: dynamic departure (dry run)
An administrator may explicitly create a trip with nabu_recall.proactive_travel_create, specifying an existing configured recipient, destination, arrival timestamp, origin (default zone.home), and reminder message. Alternatively provide calendar_entity, event_title and event_day, using an allowlisted calendar. A timed event must uniquely match its title on that local day. Its location is used unless an explicit destination is provided. If that event is changed, ambiguous or removed during a check, the task moves to needs_review; the calendar is never mutated. Both proactive and Waze options must be enabled.

Per-task arrival_buffer and preparation override recipient defaults (including zero). Automatic checks start six hours before arrival, recur every 15 minutes or every five minutes during the final hour before the calculated warning, and stop at trigger or expiry. Automatic Waze requests are limited to one concurrent request per entry and at least 30 seconds between check starts. This is a local-trip policy, not a guarantee of timely departure for long journeys. Waze estimates are not promises of future arrival. Explicit long-distance planning and shared API quota handling remain future work.

Only the recipient's person entity may be used as a dynamic person origin; use it only with that person's permission. Fixed origin is preferable for testing. A successful dry-run stores the latest triggering travel plan, but does not send phone/voice notifications. HA Storage is not an encrypted vault. No sensitive reminder content should be stored. App UI, natural-language trip creation, authenticated creator mapping and actual delivery remain unfinished. Do not deploy on the production HA instance before integration and regression testing.
