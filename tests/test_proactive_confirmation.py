"""Offline tests of the live reminder confirmation boundary."""
import importlib
import sys
import unittest
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import ANY, AsyncMock, Mock, patch

ROOT = Path(__file__).resolve().parents[1] / "custom_components/nabu_recall"
package = ModuleType("_recall_confirmation_test")
package.__path__ = [str(ROOT)]
sys.modules[package.__name__] = package
confirmation = importlib.import_module(package.__name__ + ".proactive_confirmation")
drafts = importlib.import_module(package.__name__ + ".proactive_draft")


class ConfirmationTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.entry = SimpleNamespace(options={
            "proactive_enabled": True, "proactive_delivery_enabled": True,
            "proactive_recipients": {"person.test": "notify.test"},
            "proactive_satellites": ["assist_satellite.test"],
        })
        self.hass = SimpleNamespace(config=SimpleNamespace(time_zone="Europe/Budapest"),
            states={"person.test": SimpleNamespace(attributes={"friendly_name": "Test"}),
                    "notify.test": object(), "assist_satellite.test": object(),
                    "sensor.test": SimpleNamespace(attributes={"friendly_name": "Sensor"})},
            services=SimpleNamespace(has_service=Mock(return_value=True)))
        self.registry = SimpleNamespace(create=AsyncMock(return_value="task"))
        self.trigger = {"type": "time", "at": "2099-01-01T10:00:00+01:00"}

    def proposal(self, channel="phone"):
        return confirmation.prepare(self.hass, self.entry, "person.test",
                                    "Test reminder", self.trigger, channel)

    async def test_proposal_then_save(self):
        proposal = self.proposal()
        self.registry.create.assert_not_awaited()
        self.assertIn("2099.01.01. 10:00", confirmation.describe(self.hass, proposal))
        self.assertEqual(await confirmation.commit(self.hass, self.entry, self.registry, proposal), "task")
        self.registry.create.assert_awaited_once_with("Test reminder", proposal["trigger"],
            recipient="person.test", deliver_enabled=True, allow_shared_voice=False, start_conversation=False, phone_and_primary=False, precondition=ANY)

    async def test_revision_changed(self):
        proposal = self.proposal()
        self.entry.options["proactive_voice_both"] = True
        with self.assertRaises(ValueError):
            await confirmation.commit(self.hass, self.entry, self.registry, proposal)
        self.registry.create.assert_not_awaited()

    async def test_target_removed(self):
        proposal = self.proposal()
        self.hass.states.pop("notify.test")
        with self.assertRaises(ValueError):
            await confirmation.commit(self.hass, self.entry, self.registry, proposal)
        self.registry.create.assert_not_awaited()

    async def test_voice_requires_separate_permission(self):
        proposal = self.proposal("voice")
        self.assertIn("közös hangos bemondás", confirmation.describe(self.hass, proposal))
        await confirmation.commit(self.hass, self.entry, self.registry, proposal)
        self.assertTrue(self.registry.create.call_args.kwargs["allow_shared_voice"])
        self.assertFalse(self.registry.create.call_args.kwargs["start_conversation"])

    async def test_conversation_opt_in(self):
        with self.assertRaises(ValueError):
            self.proposal("conversation")
        self.entry.options["proactive_conversation_enabled"] = True
        proposal = self.proposal("conversation")
        await confirmation.commit(self.hass, self.entry, self.registry, proposal)
        self.assertTrue(self.registry.create.call_args.kwargs["start_conversation"])

    def test_expired_time_rejected(self):
        self.trigger["at"] = "2000-01-01T10:00:00+01:00"
        with self.assertRaises(ValueError):
            self.proposal()

    def test_confirmation_exact(self):
        for text in ("Igen.", "Igen, mentsd el!", "Jóváhagyom"):
            self.assertTrue(confirmation.is_confirmation(text))
        for text in ("igen, de holnap", "nem", "kapcsold fel a lámpát", "igen és töröld"):
            self.assertFalse(confirmation.is_confirmation(text))

    def test_session_single_use(self):
        cache = drafts.Drafts()
        key = ("conversation", None, "device", "satellite")
        self.assertTrue(cache.put_confirmation(key, self.proposal()))
        self.assertIsNone(cache.take(("conversation", None, "other", "satellite")))
        self.assertEqual(cache.take(key)["operation"], "confirm")
        self.assertIsNone(cache.take(key))

    def test_expiry(self):
        cache = drafts.Drafts()
        key = ("conversation", None, "device", "satellite")
        with patch.object(drafts, "monotonic", return_value=0):
            cache.put_confirmation(key, self.proposal())
        with patch.object(drafts, "monotonic", return_value=drafts.TTL + 1):
            self.assertIsNone(cache.take(key))

    def test_unknown_session(self):
        self.assertFalse(drafts.Drafts().put_confirmation(None, self.proposal()))


    def test_natural_state_confirmation_preserves_actual_entity_and_message(self):
        self.hass.states["person.test"].attributes["friendly_name"] = "Apa"
        self.hass.states["light.test"] = SimpleNamespace(attributes={"friendly_name":"Garázsvilágítás"})
        self.trigger = {"type":"state", "entity_id":"light.test", "to":"off"}
        proposal = confirmation.prepare(self.hass, self.entry, "person.test",
                                        "Ellenőrizd a multimétert.", self.trigger, "voice")
        spoken = confirmation.describe(self.hass, proposal)
        self.assertIn("lekapcsolódik a Garázsvilágítás", spoken)
        self.assertIn("Apa", spoken)
        self.assertIn("Ellenőrizd a multimétert.", spoken)
        self.assertNotIn("..", spoken)
        self.assertNotIn("állapota erre változik: off", spoken)
        self.assertIn("Mentsem", spoken)
        self.assertEqual(proposal["trigger"], self.trigger)

    def test_light_on_and_switch_off_are_distinguished_from_binary_sensor(self):
        for entity, state, expected in (("light.test", "on", "felkapcsolódik"),
                                         ("switch.test", "off", "kikapcsol"),
                                         ("binary_sensor.test", "on", "aktív lesz")):
            with self.subTest(entity=entity):
                self.hass.states[entity] = SimpleNamespace(attributes={"friendly_name":"Teszt"})
                self.trigger = {"type":"state", "entity_id":entity, "to":state}
                spoken = confirmation.describe(self.hass, self.proposal())
                self.assertIn(expected, spoken)
                self.assertIn("Teszt", spoken)

    def test_unknown_state_keeps_exact_target(self):
        self.trigger = {"type":"state", "entity_id":"sensor.test", "to":"custom_state"}
        self.assertIn("custom_state", confirmation.describe(self.hass, self.proposal()))

    def test_confirmation_explicitly_distinguishes_question_from_announcement(self):
        self.entry.options["proactive_conversation_enabled"] = True
        spoken = confirmation.describe(self.hass, self.proposal("conversation"))
        self.assertIn("választ is várok", spoken)
        self.assertNotIn("választ is várok", confirmation.describe(self.hass, self.proposal("voice")))
        self.assertIn("telefonos", spoken)

    def test_registered_alias_used_only_when_named_in_request(self):
        self.hass.states["light.test"] = SimpleNamespace(attributes={"friendly_name":"Garage light"})
        self.trigger = {"type":"state", "entity_id":"light.test", "to":"off"}
        proposal = self.proposal("voice")
        with patch.object(confirmation, "_entity_aliases", return_value=["Garázsvilágítás", "Másik alias"]):
            self.assertIn("Garázsvilágítás", confirmation.describe(self.hass, proposal,
                          request_text="amikor lekapcsolódik a garázsvilágítás"))
            self.assertIn("Garage light", confirmation.describe(self.hass, proposal,
                          request_text="amikor lekapcsolódik a lámpa"))

    async def test_default_combined_delivery(self):
        proposal = self.proposal(None)
        self.assertEqual(proposal["channel"], "both")
        await confirmation.commit(self.hass, self.entry, self.registry, proposal)
        self.assertTrue(self.registry.create.call_args.kwargs["phone_and_primary"])

    async def test_live_cancellation_confirmed(self):
        self.registry.admin_change = AsyncMock(return_value={"status": "cancelled"})
        proposal = dict(operation="cancel", task_id="task", task_revision="rev",
                        revision=confirmation.revision(self.entry.options), recipient="person.test",
                        message="Test", trigger=self.trigger)
        self.assertIn("Visszavonjam", confirmation.describe(self.hass, proposal))
        await confirmation.commit(self.hass, self.entry, self.registry, proposal)
        self.registry.admin_change.assert_awaited_once_with("task", "rev", "cancel", precondition=ANY)
        self.registry.create.assert_not_awaited()

    async def test_hu_relative_revision_preserves_recipient_message_channel_and_requires_commit(self):
        from datetime import datetime, timedelta, timezone
        original=self.proposal("voice")
        for phrase in ("Inkább tíz perc múlva!", "Legyen tíz perc múlva!",
                       "Igen, de inkább tíz perc múlva.", "Nem, legyen tíz perc múlva.",
                       "Tíz perc múlva legyen."):
            with self.subTest(phrase=phrase):
                before=datetime.now(timezone.utc)
                revised=confirmation.revise_confirmation_time(self.hass,self.entry,original,phrase)
                after=datetime.now(timezone.utc)
                self.assertIsNotNone(revised)
                at=datetime.fromisoformat(revised["trigger"]["at"])
                self.assertLessEqual(before+timedelta(minutes=10),at)
                self.assertLessEqual(at,after+timedelta(minutes=10))
                for field in ("recipient","message","channel","revision"):
                    self.assertEqual(revised[field],original[field])
                self.assertNotEqual(revised["trigger"]["at"],original["trigger"]["at"])
                self.registry.create.assert_not_awaited()
        await confirmation.commit(self.hass,self.entry,self.registry,revised)
        self.registry.create.assert_awaited_once()
        self.assertEqual(self.registry.create.await_args.args[1],revised["trigger"])

    def test_hu_revision_ambiguous_negative_or_other_scope_is_not_guessed(self):
        original=self.proposal()
        for phrase in ("Nem tíz perc múlva!", "Nem legyen tíz perc múlva!",
                       "Öt vagy tíz perc múlva!", "Inkább holnap!", "Tíz perc múlva?",
                       "Inkább telefonon!", "Igen, de várj!", "Mínusz öt perc múlva!"):
            with self.subTest(phrase=phrase):
                self.assertIsNone(confirmation.revise_confirmation_time(self.hass,self.entry,original,phrase))
        self.assertIsNone(confirmation.revise_confirmation_time(self.hass,self.entry,dict(original,operation="cancel"),"Tíz perc múlva."))
        self.assertIsNone(confirmation.revise_confirmation_time(self.hass,self.entry,dict(original,trigger={"type":"state"}),"Tíz perc múlva."))
        self.entry.options["proactive_voice_both"]=True
        with self.assertRaises(ValueError):
            confirmation.revise_confirmation_time(self.hass,self.entry,original,"Tíz perc múlva.")
        self.registry.create.assert_not_awaited()

    def test_hu_affirmation_is_not_a_question_or_conditional_consent(self):
        for phrase in ("Igen?", "Rendben?", "Igen, de ne most!", "Igen, ha Apa otthon van.",
                       "Igen és töröld!", "Persze, hogy nem.", "Jó lenne, ha elmentenéd holnap.",
                       "Nem, mentsd el holnap!"):
            with self.subTest(phrase=phrase):
                self.assertFalse(confirmation.is_confirmation(phrase))

    async def test_hu_confirmed_proposal_revalidated_after_storage_wait(self):
        import asyncio
        import copy
        from importlib import import_module
        registry_type=import_module(package.__name__+".proactive_store").TaskRegistry
        for change in ("routing","disabled","recipient_removed"):
            with self.subTest(change=change):
                original_options=copy.deepcopy(self.entry.options)
                original_states=dict(self.hass.states)
                entered=asyncio.Event()
                resume=asyncio.Event()
                class Storage:
                    data=None
                    async def async_load(self):
                        entered.set()
                        await resume.wait()
                        return copy.deepcopy(self.data)
                    async def async_save(self, data):
                        self.data=copy.deepcopy(data)
                storage=Storage()
                registry=registry_type(storage,lambda:self.entry.options.get("proactive_enabled"))
                proposal=confirmation.prepare(self.hass,self.entry,"person.test",
                    "Vedd ki a kenyeret a sütőből!",self.trigger)
                job=asyncio.create_task(confirmation.commit(self.hass,self.entry,registry,proposal))
                try:
                    await asyncio.wait_for(entered.wait(),2)
                    if change=="routing":
                        self.entry.options["proactive_recipients"]["person.test"]="notify.other"
                        self.hass.states["notify.other"]=object()
                    elif change=="disabled":
                        self.entry.options["proactive_enabled"]=False
                    else:
                        self.hass.states.pop("person.test")
                    resume.set()
                    with self.assertRaises((ValueError,RuntimeError)):
                        await asyncio.wait_for(job,2)
                    self.assertIsNone(storage.data)
                finally:
                    resume.set()
                    await asyncio.gather(job,return_exceptions=True)
                    self.entry.options=original_options
                    self.hass.states=original_states

    async def test_hu_cancel_proposal_revalidated_after_storage_wait(self):
        import asyncio
        import copy
        from importlib import import_module
        store_module=import_module(package.__name__+".proactive_store")
        class Storage:
            data=None
            pause=False
            async def async_load(self):
                if self.pause:
                    entered.set()
                    await resume.wait()
                return copy.deepcopy(self.data)
            async def async_save(self,data):
                self.data=copy.deepcopy(data)
        entered=asyncio.Event()
        resume=asyncio.Event()
        storage=Storage()
        registry=store_module.TaskRegistry(storage,True)
        tid=await confirmation.commit(self.hass,self.entry,registry,self.proposal())
        task=(await registry.list_tasks())[0]
        proposal={"operation":"cancel","task_id":tid,"task_revision":store_module.task_revision(task),
                  "revision":confirmation.revision(self.entry.options)}
        storage.pause=True
        job=asyncio.create_task(confirmation.commit(self.hass,self.entry,registry,proposal))
        try:
            await asyncio.wait_for(entered.wait(),2)
            self.entry.options["proactive_enabled"]=False
            resume.set()
            with self.assertRaises((ValueError,RuntimeError)):
                await asyncio.wait_for(job,2)
            self.assertEqual(storage.data["tasks"][tid]["status"],"pending")
        finally:
            resume.set()
            await asyncio.gather(job,return_exceptions=True)
