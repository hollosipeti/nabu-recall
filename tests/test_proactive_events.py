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

    async def test_hu_confirmed_reminder_full_file_lifecycle_and_duplicate_trigger(self):
        import tempfile
        from zoneinfo import ZoneInfo
        storage_module=importlib.import_module(package.__name__+".proactive_storage")
        store_module=importlib.import_module(package.__name__+".proactive_store")
        confirmation=importlib.import_module(package.__name__+".proactive_confirmation")
        delivery=importlib.import_module(package.__name__+".proactive_delivery")
        for home, hour, failure, expected, channels in (
                (True,12,False,"submitted",["notify","assist_satellite"]),
                (False,12,False,"submitted",["notify"]),
                (True,23,False,"submitted",["notify"]),
                (False,12,True,"delivery_unknown",["notify"])):
            with self.subTest(home=home,hour=hour,failure=failure), tempfile.TemporaryDirectory() as tmp:
                entry=SimpleNamespace(options={"proactive_enabled":True,"proactive_delivery_enabled":True,
                    "proactive_recipients":{"person.test":"notify.test"},
                    "proactive_satellites":["assist_satellite.primary","assist_satellite.secondary"]})
                states={"person.test":SimpleNamespace(state="home" if home else "not_home",attributes={"friendly_name":"Peti"}),
                        "notify.test":SimpleNamespace(state="unknown"),
                        "assist_satellite.primary":SimpleNamespace(state="idle",attributes={"supported_features":3}),
                        "assist_satellite.secondary":SimpleNamespace(state="idle",attributes={"supported_features":3})}
                service=AsyncMock(side_effect=RuntimeError("test delivery failure") if failure else None)
                hass=SimpleNamespace(config=SimpleNamespace(time_zone="Europe/Budapest",
                    path=lambda *parts:str(Path(tmp).joinpath(*parts))),states=states,
                    services=SimpleNamespace(has_service=Mock(return_value=True),async_call=service),
                    async_add_executor_job=asyncio.to_thread)
                storage=storage_module.StrictTaskStorage(hass,"nabu_recall.proactive.test")
                registry=store_module.TaskRegistry(storage,True)
                trigger={"type":"time","at":(datetime.now(timezone.utc)+timedelta(minutes=30)).isoformat()}
                proposal=confirmation.prepare(hass,entry,"person.test","Vedd ki a kenyeret a sütőből!",trigger)
                self.assertIsNone(await storage.async_load())
                self.assertTrue(confirmation.is_confirmation("Igen, mentsd el!"))
                tid=await confirmation.commit(hass,entry,registry,proposal)
                registry=store_module.TaskRegistry(storage,True)
                row,=await registry.list_tasks()
                self.assertEqual(row["status"],"pending")
                self.assertEqual(row["id"],tid)
                self.assertEqual(row["recipient"],"person.test")
                self.assertEqual(row["message"],"Vedd ki a kenyeret a sütőből!")
                manager=events.EventManager(hass,entry,registry)
                with patch.object(delivery,"datetime",wraps=datetime) as clock:
                    clock.now.return_value=datetime(2099,1,1,hour,tzinfo=ZoneInfo("Europe/Budapest"))
                    await asyncio.gather(manager._resolve(tid,row["trigger"],"triggered"),
                                         manager._resolve(tid,row["trigger"],"triggered"))
                self.assertEqual([call.args[0] for call in service.await_args_list],channels)
                self.assertEqual(service.await_args_list[0].args[2]["entity_id"],"notify.test")
                if len(channels)==2:
                    self.assertEqual(service.await_args_list[1].args[2]["entity_id"],"assist_satellite.primary")
                reloaded=store_module.TaskRegistry(storage,True)
                await reloaded.recover_interrupted_delivery()
                history=await reloaded.admin_page("history")
                self.assertEqual(history["total"],1)
                saved=history["tasks"][0]
                self.assertEqual(saved["status"],expected)
                self.assertEqual([a["channel"] for a in saved["delivery_report"]["attempts"]],
                                 ["phone"]+["voice"]*(len(channels)==2))
                manager=events.EventManager(hass,entry,reloaded)
                await manager._resolve(tid,row["trigger"],"triggered")
                self.assertEqual(service.await_count,len(channels))

    async def test_hu_failed_claim_write_never_dispatches_and_restart_does_not_replay(self):
        import tempfile
        storage_module=importlib.import_module(package.__name__+".proactive_storage")
        store_module=importlib.import_module(package.__name__+".proactive_store")
        with tempfile.TemporaryDirectory() as tmp:
            hass=SimpleNamespace(config=SimpleNamespace(path=lambda *parts:str(Path(tmp).joinpath(*parts))),
                async_add_executor_job=asyncio.to_thread)
            storage=storage_module.StrictTaskStorage(hass,"nabu_recall.proactive.test")
            registry=store_module.TaskRegistry(storage,True)
            trigger={"type":"time","at":(datetime.now(timezone.utc)+timedelta(minutes=5)).isoformat()}
            tid=await registry.create("Vidd ki a kukát!",trigger,recipient="person.test",deliver_enabled=True)
            self.assertTrue(await registry.mark_triggered(tid,trigger))
            manager=events.EventManager(hass,self.entry,registry)
            with patch.object(storage_module.os,"replace",side_effect=OSError("test disk failure")), patch.object(events,"deliver",AsyncMock()) as deliver:
                with self.assertRaises(OSError):
                    await manager._deliver_once(tid)
                deliver.assert_not_awaited()
            self.assertEqual((await registry.list_tasks())[0]["status"],"triggered")
            reloaded=store_module.TaskRegistry(storage,True)
            await reloaded.recover_interrupted_delivery()
            self.assertEqual((await reloaded.list_tasks())[0]["status"],"delivery_blocked")
            manager=events.EventManager(hass,self.entry,reloaded)
            with patch.object(events,"deliver",AsyncMock()) as deliver:
                await manager._deliver_once(tid)
                deliver.assert_not_awaited()
