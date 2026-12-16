"""Series confirmation is a one-time local decision, not a second model plan."""
import unittest
import importlib.util
import sys
import types
from contextvars import ContextVar
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch
from test_semantic_calendar_isolation import HA, extract

spec=importlib.util.spec_from_file_location("series_reply_policy",HA/"proactive_draft.py")
policy=importlib.util.module_from_spec(spec)
spec.loader.exec_module(policy)


def actual_confirmation_policy(text):
    package=types.ModuleType("series_confirmation_test_package")
    package.__path__=[]
    with patch.dict(sys.modules,{"series_confirmation_test_package":package,
                                "series_confirmation_test_package.proactive_draft":policy}):
        fn=extract(HA/"calendar_mutation.py","series_confirmation_reply",
                   {"__package__":"series_confirmation_test_package"})
        return fn(text)


class SeriesConfirmationTests(unittest.IsolatedAsyncioTestCase):
    def test_real_approval_policy_rejects_questions_and_compound_commands(self):
        for text in ("Megerősítem!","Igen!","Biztos","Biztosan.","Persze!",
                     "IGEN, biztosan!","Persze, hogy igen.","Jóváhagyom."):
            with self.subTest(text=text):
                self.assertTrue(actual_confirmation_policy(text))
        for text in ("Igen?","Biztos?","Biztosan?!","Persze?","Nem biztos.",
                     "Mégsem!","Mentsd el!","Igen, de csak a holnapit!",
                     "Persze, de mégse!","Igen, kapcsold fel a lámpát!"):
            with self.subTest(text=text):
                self.assertFalse(actual_confirmation_policy(text))

    async def asyncSetUp(self):
        self.now=100.0
        self.original="Töröld a teljes Recall teszt sorozatot a naptárból!"
        self.turn=ContextVar("turn",default={"conversation_id":"session"})
        self.text=ContextVar("text",default=self.original)
        self.hass=SimpleNamespace(data={})
        self.item={"id":"parent","etag":"etag-1","summary":"Recall teszt"}
        self.expected=("provider-calendar","parent","etag-1","recall teszt")
        self.key=("session","user","device","satellite")
        self.values={"action":"delete","scope":"series","calendar":"calendar.test",
                     "title":"Recall teszt","date":"2026-12-17"}
        self.prepared={"values":dict(self.values),"assistant":"conversation",
                       "calendar_name":"Test calendar","original":self.original}
        def block():
            self.turn.get()["write_blocked"]=True
        def ensure():
            if self.turn.get().get("write_blocked") or self.turn.get().get("write_attempted"):
                raise ValueError("Blocked")
        self.require=extract(HA/"calendar_mutation.py","require_series_delete_confirmation",{
            "calendar_turn":self.turn,"calendar_user_text":self.text,"monotonic":lambda:self.now,
            "normalize_title":lambda s:s.casefold(),"block_calendar_write":block,
            "ensure_calendar_write_allowed":ensure})
        self.agent=SimpleNamespace(hass=self.hass,
            entry=SimpleNamespace(entry_id="entry",options={"google_calendar_edit":True,
                "calendar_entity":"calendar.default"},data={"upstream":"conversation.test"}),
            _reminder_reply=Mock(side_effect=lambda u,s,c,*a:(s,c)))
        self.user=SimpleNamespace(text="Megerősítem!",conversation_id="session",
            context=SimpleNamespace(user_id="user"),device_id="device",satellite_id="satellite")
        self.chat=SimpleNamespace(conversation_id="session")
        self.current_item=dict(self.item)
        self.google_target=object()
        async def edit(values):
            self.assertEqual(values,self.values)
            self.assertEqual(self.text.get(),self.original)
            self.assertEqual(self.turn.get()["semantic_calendar_action"],"delete")
            self.require(self.hass,"provider-calendar",self.current_item)
            self.turn.get()["write_attempted"]=True
            return {"status":"deleted","scope":"series","title":self.current_item["summary"]}
        self.engine=SimpleNamespace(edit=AsyncMock(side_effect=edit))
        self.factory=Mock(return_value=self.engine)
        self.fn=extract(HA/"conversation.py","_process_series_confirmation",{
            "session_key":lambda u,c:(c,u.context.user_id,u.device_id,u.satellite_id),
            "monotonic":lambda:self.now,"is_cancel":lambda s:s=="Mégsem!",
            "is_undecided":lambda s:s=="Még nem tudom",
            "series_confirmation_reply":actual_confirmation_policy,
            "calendar_turn":self.turn,"calendar_user_text":self.text,
            "CalendarEngine":self.factory,"SimpleNamespace":SimpleNamespace,
            "google_target":self.google_target},cls="RecallAgent")

    def prepare(self):
        turn={"conversation_id":"session","semantic_calendar_action":"delete",
              "series_confirmation_candidate":self.prepared}
        self.turn.set(turn)
        with self.assertRaisesRegex(ValueError,"Biztosan töröljem"):
            self.require(self.hass,"provider-calendar",self.item)
        self.assertTrue(turn["write_blocked"])
        self.assertNotIn("write_attempted",turn)
        draft={**turn["series_confirmation_draft"],"key":self.key,
               "entry_id":"entry","upstream":"conversation.test"}
        self.assertEqual(draft["expected"],self.expected)
        self.assertIn("Test calendar",draft["question"])
        self.chat._nabu_calendar_confirmation=draft
        self.turn.set({"conversation_id":"session"})
        self.text.set(self.user.text)
        return draft

    async def confirm(self,draft,enabled=True):
        return await self.fn(self.agent,self.user,self.chat,draft,enabled=enabled)

    async def test_short_reply_executes_exact_target_and_original_text(self):
        draft=self.prepare()
        result=await self.confirm(draft)
        self.assertEqual(result,("Töröltem a teljes Recall teszt sorozatot.","session"))
        self.engine.edit.assert_awaited_once_with(self.values)
        self.assertIsNone(self.chat._nabu_calendar_confirmation)
        replay=await self.confirm(draft)
        self.assertIn("Nincs aktív",replay[0])
        self.engine.edit.assert_awaited_once_with(self.values)
        self.assertEqual(self.text.get(),self.user.text)
        self.assertNotIn("series_confirmation_expected",self.turn.get())
        self.assertIs(self.factory.call_args.args[1].context,self.user.context)
        self.assertEqual(self.factory.call_args.args[1].assistant,"conversation")
        self.assertEqual(self.factory.call_args.args[2],"calendar.default")

    async def test_natural_short_answers_confirm_bound_series(self):
        for text in ("Biztos", "Biztosan!", "Igen.", "Persze!"):
            with self.subTest(text=text):
                self.user.text=text
                draft=self.prepare()
                self.engine.edit.reset_mock()
                result=await self.confirm(draft)
                self.assertEqual(result,("Töröltem a teljes Recall teszt sorozatot.","session"))
                self.engine.edit.assert_awaited_once_with(self.values)
                self.assertIsNone(self.chat._nabu_calendar_confirmation)

    async def test_changed_etag_blocks_before_provider_write(self):
        draft=self.prepare()
        self.current_item["etag"]="etag-new"
        spoken,_=await self.confirm(draft)
        self.assertIn("megváltozott",spoken)
        self.assertFalse(self.turn.get().get("write_attempted"))
        self.assertTrue(self.turn.get()["write_blocked"])
        self.assertIsNone(self.chat._nabu_calendar_confirmation)

    async def test_changed_parent_blocks_before_provider_write(self):
        draft=self.prepare()
        self.current_item["id"]="different-parent"
        spoken,_=await self.confirm(draft)
        self.assertIn("megváltozott",spoken)
        self.assertFalse(self.turn.get().get("write_attempted"))

    async def test_expired_confirmation_never_calls_engine(self):
        draft=self.prepare()
        self.now+=121
        spoken,_=await self.confirm(draft)
        self.assertIn("lejárt",spoken)
        self.factory.assert_not_called()

    async def test_other_satellite_never_calls_engine(self):
        draft=self.prepare()
        self.user.satellite_id="other-satellite"
        await self.confirm(draft)
        self.factory.assert_not_called()

    async def test_cancellation_and_unrelated_reply_never_call_engine(self):
        for text in ("Mégsem!","Kapcsold fel a lámpát!","Igen?"):
            draft=self.prepare()
            self.user.text=text
            await self.confirm(draft)
            self.assertIsNone(self.chat._nabu_calendar_confirmation)
        self.factory.assert_not_called()

    async def test_indecision_preserves_original_deadline(self):
        draft=self.prepare()
        self.user.text="Még nem tudom"
        self.now+=10
        result=await self.confirm(draft)
        self.assertEqual(result,(draft["question"],"session"))
        self.assertIs(self.chat._nabu_calendar_confirmation,draft)
        self.assertEqual(draft["expires"],220.0)
        self.factory.assert_not_called()

    async def test_disabled_feature_and_changed_configuration_fail_closed(self):
        draft=self.prepare()
        await self.confirm(draft,enabled=False)
        self.factory.assert_not_called()
        draft=self.prepare()
        self.agent.entry.options["google_calendar_edit"]=False
        await self.confirm(draft)
        self.factory.assert_not_called()
        draft=self.prepare()
        self.agent.entry.data["upstream"]="different-agent"
        await self.confirm(draft)
        self.factory.assert_not_called()

    async def test_invalid_scope_cannot_be_substituted(self):
        draft=self.prepare()
        draft["values"]["scope"]="single"
        await self.confirm(draft)
        self.factory.assert_not_called()

    async def test_unknown_result_is_not_retried(self):
        draft=self.prepare()
        self.engine.edit.side_effect=TimeoutError()
        spoken,_=await self.confirm(draft)
        self.assertIn("nem igazolt",spoken)
        self.engine.edit.assert_awaited_once()
        self.assertIsNone(self.chat._nabu_calendar_confirmation)

if __name__=="__main__":
    unittest.main()
