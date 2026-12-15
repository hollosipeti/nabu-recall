"""Offline scheduler tests using real event-manager methods and mocked HA actions."""
import asyncio
import importlib
import sys
import unittest
from datetime import datetime, timedelta, timezone
from enum import IntFlag
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

ROOT = Path(__file__).resolve().parents[1] / "custom_components/nabu_recall"
package = ModuleType("_recall_event_test")
package.__path__ = [str(ROOT)]
sys.modules[package.__name__] = package


class Feature(IntFlag):
    ANNOUNCE = 1
    START_CONVERSATION = 2


core = ModuleType("homeassistant.core")
core.callback = lambda func: func
events_stub = ModuleType("homeassistant.helpers.event")
events_stub.async_track_point_in_utc_time = Mock()
events_stub.async_track_state_change_event = Mock()
satellite = ModuleType("homeassistant.components.assist_satellite")
satellite.AssistSatelliteEntityFeature = Feature
with patch.dict(sys.modules, {"homeassistant.core": core, "homeassistant.helpers.event": events_stub,
                             "homeassistant.components.assist_satellite": satellite}):
    events = importlib.import_module(package.__name__ + ".proactive_events")


class EventTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.now = datetime.now(timezone.utc)
        self.task = {"id": "test", "delivery_started_at": self.now.isoformat(), "trigger": {"type": "travel", "arrival_at": (self.now + timedelta(hours=1)).isoformat()},
                     "travel_plan": {"estimated_at": self.now.isoformat()}}
        self.entry = SimpleNamespace(options={"proactive_enabled": True, "proactive_delivery_enabled": True,
                                              "proactive_waze_enabled": True})
        self.registry = SimpleNamespace(claim_delivery=AsyncMock(return_value=self.task), finish_delivery=AsyncMock(), block_unclaimed=AsyncMock())
        self.manager = events.EventManager(SimpleNamespace(), self.entry, self.registry)
        self.rev = events.revision(self.entry.options)

    async def test_history_scheduled_once_and_reconfigured(self):
        self.registry.purge_history = AsyncMock()
        with patch.object(events, "async_track_point_in_utc_time") as timer:
            await self.manager._maintain_history()
            await self.manager._maintain_history()
            self.registry.purge_history.assert_awaited_once_with(14)
            timer.assert_called_once()
            self.entry.options["proactive_history_days"] = 7
            await self.manager._maintain_history()
            self.registry.purge_history.assert_awaited_with(7)
            self.assertEqual(timer.call_count, 2)
            self.entry.options["proactive_history_days"] = 0
            await self.manager._maintain_history()
            self.assertIsNone(self.manager._maintenance_cancel)

    async def test_fresh_travel_dispatch(self):
        with patch.object(events, "deliver", AsyncMock(return_value="submitted")) as dispatch:
            await self.manager._deliver_once("test", self.rev)
            dispatch.assert_awaited_once()
        self.registry.finish_delivery.assert_awaited_once_with("test", "submitted", expected_delivery=self.task["delivery_started_at"])

    async def test_failure_logs_class_and_never_retries(self):
        self.task["trigger"] = {"type":"time"}
        with patch.object(events, "deliver", AsyncMock(side_effect=RuntimeError("PRIVATE_MESSAGE"))) as dispatch:
            with self.assertLogs(events._LOGGER, level="WARNING") as logs:
                await self.manager._deliver_once("test")
            dispatch.assert_awaited_once()
        self.assertIn("RuntimeError", " ".join(logs.output))
        self.assertNotIn("PRIVATE_MESSAGE", " ".join(logs.output))
        self.registry.finish_delivery.assert_awaited_once_with("test", "delivery_unknown", expected_delivery=self.task["delivery_started_at"])

    async def test_stale_estimate_blocked(self):
        self.task["travel_plan"]["estimated_at"] = (self.now - timedelta(minutes=6)).isoformat()
        with patch.object(events, "deliver", AsyncMock()) as dispatch:
            await self.manager._deliver_once("test", self.rev)
            dispatch.assert_not_awaited()
        self.registry.finish_delivery.assert_awaited_once_with("test", "delivery_blocked", expected_delivery=self.task["delivery_started_at"])

    async def test_changed_config_blocked(self):
        self.entry.options["proactive_waze_enabled"] = False
        with patch.object(events, "deliver", AsyncMock()) as dispatch:
            await self.manager._deliver_once("test", self.rev)
            dispatch.assert_not_awaited()
        self.registry.finish_delivery.assert_awaited_once_with("test", "delivery_blocked", expected_delivery=self.task["delivery_started_at"])

    async def test_past_arrival_blocked(self):
        self.task["trigger"]["arrival_at"] = (self.now - timedelta(seconds=1)).isoformat()
        with patch.object(events, "deliver", AsyncMock()) as dispatch:
            await self.manager._deliver_once("test", self.rev)
            dispatch.assert_not_awaited()
        self.registry.finish_delivery.assert_awaited_once_with("test", "delivery_blocked", expected_delivery=self.task["delivery_started_at"])

    async def test_close_cancels_waiting_jobs(self):
        job = asyncio.create_task(asyncio.sleep(100))
        self.manager._jobs.add(job)
        await self.manager.close()
        self.assertTrue(job.cancelled())
        self.assertTrue(self.manager._closed)


    async def test_disabled_delivery_closes_unclaimed_task(self):
        self.entry.options["proactive_delivery_enabled"] = False
        await self.manager._deliver_once("test", self.rev)
        self.registry.claim_delivery.assert_not_awaited()
        self.registry.block_unclaimed.assert_awaited_once_with("test")

    async def test_config_changed_during_claim(self):
        async def claim(task_id):
            self.entry.options["proactive_delivery_enabled"] = False
            return self.task
        self.registry.claim_delivery.side_effect = claim
        with patch.object(events, "deliver", AsyncMock()) as dispatch:
            await self.manager._deliver_once("test", self.rev)
            dispatch.assert_not_awaited()
        self.registry.finish_delivery.assert_awaited_once_with("test", "delivery_blocked", expected_delivery=self.task["delivery_started_at"])


    async def test_calendar_changed_before_dispatch(self):
        self.task["trigger"]["calendar"] = {"entity_id": "calendar.test"}
        with patch.object(events, "revalidate_calendar", AsyncMock(return_value=False)) as check, patch.object(events, "deliver", AsyncMock()) as dispatch:
            await self.manager._deliver_once("test", self.rev)
            check.assert_awaited_once()
            dispatch.assert_not_awaited()
        self.registry.finish_delivery.assert_awaited_once_with("test", "delivery_blocked", expected_delivery=self.task["delivery_started_at"])

    async def test_far_calendar_hint_no_waze(self):
        trigger = {"type": "travel", "arrival_at": (self.now + timedelta(days=2)).isoformat(),
                   "calendar": {"entity_id": "calendar.test"}}
        self.registry.list_tasks = AsyncMock(return_value=[{"id": "test", "status": "pending", "trigger": trigger}])
        self.registry.mark_triggered = AsyncMock(return_value=True)
        with patch.object(events, "revalidate_calendar", AsyncMock(return_value=True)) as check, patch.object(events, "evaluate_travel", AsyncMock()) as quote, patch.object(self.manager, "_subscribe_travel") as subscribe:
            await self.manager._travel_check("test", trigger)
            check.assert_awaited_once()
            quote.assert_not_awaited()
            subscribe.assert_called_once()

    async def test_far_calendar_hint_missing_event(self):
        trigger = {"type": "travel", "arrival_at": (self.now + timedelta(days=2)).isoformat(),
                   "calendar": {"entity_id": "calendar.test"}}
        self.registry.list_tasks = AsyncMock(return_value=[{"id": "test", "status": "pending", "trigger": trigger}])
        self.registry.mark_triggered = AsyncMock(return_value=True)
        with patch.object(events, "revalidate_calendar", AsyncMock(return_value=False)), patch.object(events, "evaluate_travel", AsyncMock()) as quote:
            await self.manager._travel_check("test", trigger)
            quote.assert_not_awaited()
        self.registry.mark_triggered.assert_awaited_once_with("test", trigger, "needs_review", None)

    def test_calendar_hint_scoped_and_debounced(self):
        trigger = {"type": "travel", "arrival_at": (self.now + timedelta(days=2)).isoformat(),
                   "calendar": {"entity_id": "calendar.test"}}
        cancel = Mock()
        self.manager._subscriptions["test"] = (trigger, cancel)
        event = SimpleNamespace(data={"entity_id": "calendar.test", "old_state": None,
                                      "new_state": SimpleNamespace(state="off", attributes={})})
        with patch.object(self.manager, "_subscribe_travel") as subscribe:
            self.manager._calendar_changed(event)
            self.manager._subscriptions["test"] = (trigger, cancel)
            self.manager._calendar_changed(event)
            subscribe.assert_called_once()
        cancel.assert_called_once()
