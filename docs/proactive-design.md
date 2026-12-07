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
