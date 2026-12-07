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


## Alpha.10: opt-in live delivery
Proactive and delivery master options and per-task deliver_enabled must all be enabled. Existing tasks without the flag stay dry-run. For an individual recipient, an administrator configures a notify_script accepting message and task_id, and optionally an ordered list of satellites. Shared voice requires allow_shared_voice, recipient at home, idle satellite with the required capability, and local time 08:00–22:00. Only one satellite is used. start_conversation additionally requires explicit per-task and global opt-in. If voice is unsuitable before dispatch, use the configured script. No second route is attempted after an uncertain dispatch. No automatic retries of interrupted sends. Persist delivering before dispatch and submitted, delivery_unknown or delivery_blocked afterward. A submitted result means HA accepted/completed the action, not proof of receipt or listening. On restart convert interrupted delivering states to delivery_unknown. Tasks already triggered before restart are not replayed. A crash between trigger and dispatch may lose a notification; exactly-once delivery is not guaranteed.

Real-delivery task creation remains admin-only through proactive_create and proactive_travel_create; voice CRUD is dry-run only. Do not store sensitive text or assume speaker identity. Household-wide delivery and acknowledgement/snooze handling are not implemented. Shared-room presence and quiet-hour preferences are not yet configurable; the 08:00–22:00 window and disabled preannounce are interim defaults. No APP or stable-branch changes. Run full HA compatibility and device tests before production deployment.


## Alpha.11: configurable announcement policy and APP boundary
HA config-entry options remain the authoritative source: proactive_voice_start (default 08:00, inclusive), proactive_voice_end (default 22:00, exclusive) and proactive_voice_both (default false). Equal endpoints disable automatic speech. Overnight windows are supported. Simple announcements can use all configured idle compatible satellites when explicitly enabled. Initiated conversations still use one satellite only. No person floor inference. Existing emergency automations remain independent; do not route fire alarms through Recall.

APP source entry points are nabu_recall/server.py and dashboard.py. The password-gated ingress dashboard and token-authenticated bridge are separate listeners. For future APP Proactive Intelligence controls, prefer a narrow authenticated configuration/task API backed by HA, not a second settings database, browser-exposed credentials, or unrestricted HA service access. Start with read-only state, then validated changes with explicit confirmation and stale-write handling. Do not copy household-specific entity IDs or credentials into the public repository. APP UI wiring remains unfinished; APP stays 3.4.0. Voice-policy standalone tests cover default boundaries, custom minutes, midnight wrap, equal endpoints and invalid values. Device and integration tests remain required.


## Alpha.12: native entity selectors
Replace the raw recipient profile object with a native multi-select person field in HA options. New people get a profile step; use Edit existing recipient profiles to change existing selections. Each profile has a display name, optional script, multiple assist_satellite entities, optional primary satellite (must be among selected satellites), and integer preparation/arrival buffer values. Primary is stored first in the existing ordered satellites list, avoiding a second configuration representation. Existing profiles remain unchanged unless edited or deselected; cancelling the wizard does not write options. No household-specific IDs are hardcoded. Calendar selectors stay unchanged. Origin-satellite routing, zone selectors in travel task UI and APP Web UI still require implementation. Validate the actual multi-step HA form before deployment.


## Alpha.13: simplified configuration (supersedes Alpha.12 profiles)
Use HA Person friendly names and current states directly. Store only proactive_recipients (person ID to optional notify entity ID), proactive_satellites (ordered shared list, primary first), proactive_preparation (default 10) and proactive_arrival_buffer (default 15). Per-trip overrides remain. A phone notification calls notify.send_message directly; no script or separate phone integration. Native notify entities must exist in HA. Legacy service-only notify.mobile_app actions are not supported by this selector yet. A nonempty notify target may be assigned to only one person. Do not automatically infer ownership from tracker names. Legacy profile data is not used for live delivery; the options wizard preselects legacy persons but requires explicit new mappings, common targets and defaults, disables delivery at migration, and removes obsolete profile options only on successful save. Existing reminder records are not rewritten. Existing live tasks must be reviewed before re-enabling delivery. Voice opt-in per task and the announcement time window remain unchanged. No APP or stable branch changes. Seventeen isolated mapping/delivery tests passed using exact Git blob copies; HA options flow, native service validation, actual device delivery, travel and conversation regression tests remain unverified.


## Alpha.14: read-only APP dashboard
The HA integration publishes a bounded status snapshot using the existing authenticated bridge on setup, options changes and persisted task changes, coalesced by 0.5 seconds. There is no polling or new HA access token. The APP validates the exact schema and keeps only an in-memory cache, not a second authoritative configuration or task database. No task messages, GPS coordinates, calendar contents or credentials are transferred. The existing password and ingress restrictions guard the new /proactive page. Snapshot age is displayed; after 5 minutes the UI warns that current state is unverified. On APP restart, or a failed push, use the admin action nabu_recall.proactive_refresh_snapshot and reload the page; the action requests a push, not confirmation of receipt. Settings and task operations still use HA. Editable APP controls and full task details are not implemented. Both APP and integration are version 4.0.0-alpha.14 on the alpha branch; production main is untouched. Ten isolated snapshot validation/rendering tests passed against matching Git blobs; no full HA–APP integration or Docker test yet. The unchanged APP slug requires an isolated test environment; do not install over production.
