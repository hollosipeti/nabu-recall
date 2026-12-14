import importlib.util
from pathlib import Path
import unittest
from multidict import MultiDict

spec = importlib.util.spec_from_file_location("recall_tasks_ui_test", Path(__file__).resolve().parents[1] / "nabu_recall/proactive_tasks_ui.py")
ui = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ui)


class TaskUITests(unittest.TestCase):
    def setUp(self):
        self.task = {"id": "a" * 32, "revision": "b" * 64, "status": "pending", "message": "<script>unsafe</script>",
                     "recipient": "person.test", "recipient_name": "Test & user",
                     "trigger": {"type": "time", "at": "2099-01-01T10:00:00+00:00"}, "local_time": "2099.01.01. 11:00 +0100"}
        self.page = {"tasks": [self.task], "status": "all", "offset": 0, "total": 11, "time_zone": "Europe/Budapest"}
        self.form = MultiDict({"entry": "test", "task_id": self.task["id"], "revision": self.task["revision"], "csrf": "token"})

    def test_render_escaped_pending(self):
        page = ui.render_tasks("test", self.page, "token")
        self.assertNotIn("<script>", page)
        self.assertIn("&lt;script&gt;", page)
        self.assertIn("Test &amp; user", page)
        self.assertIn("2099.01.01. 11:00", page)
        self.assertIn('type="datetime-local"', page)
        self.assertIn("Következő oldal", page)
        self.assertIn('value="cancel"', page)
        self.assertNotIn('value="delete"', page)

    def test_active_history_navigation_and_details(self):
        self.page["status"] = "history"
        self.task.update(status="submitted", closed_local="2099.01.01. 10:00:00 +0100", travel_plan={"travel_minutes":34})
        page = ui.render_tasks("test", self.page, "token")
        self.assertIn("Aktív emlékeztetők", page)
        self.assertIn("<strong>Előzmények</strong>", page)
        self.assertIn("Lezárva:", page)
        self.assertIn("Waze: 34 perc", page)
        self.task["delivery_report"] = {"message":"<test>", "attempts":[{"channel":"phone", "target":"notify.test", "status":"submitted", "at":"2099-01-01T10:00:00+00:00"}]}
        page = ui.render_tasks("test", self.page, "token")
        self.assertIn("&lt;test&gt;", page)
        self.assertIn("Szolgáltatás elfogadta", page)

    def test_delivering_has_no_actions(self):
        self.task["status"] = "delivering"
        self.assertNotIn("<form", ui.render_tasks("test", self.page, "token"))

    def test_submitted_manual_ack(self):
        self.task["status"] = "submitted"
        page = ui.render_tasks("test", self.page, "token")
        self.assertIn('value="acknowledge"', page)
        self.assertIn('value="delete"', page)
        self.assertNotIn('value="edit"', page)

    def test_edit_local_time(self):
        self.form.update(action="edit", message="Changed", at="2099-01-01T18:00")
        entry, payload = ui.parse_task_form(self.form)
        self.assertEqual(entry, "test")
        self.assertEqual(payload["at"], "2099-01-01T18:00")
        self.assertEqual(payload["message"], "Changed")
        self.form["at"] = "2099-01-01T18:00+01:00"
        with self.assertRaises(ValueError):
            ui.parse_task_form(self.form)

    def test_cancel_requires_confirmation(self):
        self.form["action"] = "cancel"
        with self.assertRaises(ValueError):
            ui.parse_task_form(self.form)
        self.form["confirm"] = "1"
        self.assertEqual(ui.parse_task_form(self.form)[1]["action"], "cancel")
        self.form.add("task_id", "c" * 32)
        with self.assertRaises(ValueError):
            ui.parse_task_form(self.form)

    def test_current_briefing_source_visible(self):
        self.task["trigger"]["briefing"]={"calendar":{"entity_id":"calendar.test","day":"tomorrow"},"sensor":"sensor.test"}
        page=ui.render_tasks("test",self.page,"token")
        for part in ("friss tájékoztatás","calendar.test","jelzést követő napon","sensor.test","aktuális érték"):
            self.assertIn(part,page)

    def test_combined_delivery_label_on_normal_reminder(self):
        self.task.update(deliver_enabled=True, allow_shared_voice=True, phone_and_primary=True)
        self.assertIn("Telefon + otthon elsődleges bemondás", ui.render_tasks("test", self.page, "token"))
        self.task.pop("phone_and_primary")
        self.assertIn("Hangos bemondás", ui.render_tasks("test", self.page, "token"))
