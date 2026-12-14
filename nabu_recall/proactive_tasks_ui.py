"""Server-rendered task administration, no local task persistence."""
from html import escape
import re
from urllib.parse import urlencode

LABELS = {"active": "Aktív emlékeztetők", "history": "Előzmények", "all": "Összes", "pending": "Várakozik", "triggered": "Aktiválódott",
          "delivering": "Kézbesítés folyamatban", "submitted": "Értesítés elküldve",
          "acknowledged": "Nyugtázva", "expired": "Lejárt", "needs_review": "Ellenőrizendő",
          "delivery_unknown": "Bizonytalan kézbesítés", "delivery_blocked": "Kézbesítés blokkolva",
          "cancelled": "Visszavonva"}
TERMINAL = set(LABELS) - {"active", "history", "all", "pending", "triggered", "delivering"}


def h(value):
    return escape(str(value), quote=True)


def page_link(entry, status, offset=0):
    return "./proactive-tasks?" + urlencode({"entry": entry, "status": status, "offset": offset})


def trigger_text(trigger, local_time=None):
    kind = trigger["type"]
    if kind in ("time", "state"):
        label = (local_time or trigger["at"]) if kind == "time" else trigger["entity_id"] + " → " + trigger["to"]
        briefing = trigger.get("briefing")
        if briefing:
            parts = []
            if "calendar" in briefing:
                cal = briefing["calendar"]
                day = {"today": "a jelzés napján", "tomorrow": "a jelzést követő napon"}.get(cal["day"], cal["day"])
                parts.append(cal["entity_id"] + " – " + day)
            if "sensor" in briefing:
                parts.append(briefing["sensor"] + " – aktuális érték")
            label += "; friss tájékoztatás: " + "; ".join(parts)
        return label
    if kind == "travel":
        def place(point):
            label = trigger[point]
            if trigger.get(point + "_resolved"):
                label += " (" + trigger[point + "_resolved"] + ")"
            if trigger.get(point + "_coordinates"):
                label += " [" + trigger[point + "_coordinates"] + "]"
            if trigger.get(point + "_source"):
                label += " · forrás: " + trigger[point + "_source"]
            return label
        return place("origin") + " → " + place("destination") + "; érkezés: " + (local_time or trigger["arrival_at"])
    return kind


def form_start(entry, task, csrf, action):
    fields = {"entry": entry, "task_id": task["id"], "revision": task["revision"], "csrf": csrf, "action": action}
    return '<form method="post" action="./proactive-task-change">' + "".join(
        '<input type="hidden" name="%s" value="%s">' % (h(k), h(v)) for k, v in fields.items())


def render_tasks(entry, page, csrf):
    status, offset, total = page["status"], page["offset"], page["total"]
    parts = ['<nav><a href="./proactive">Proactive Intelligence</a></nav>',
             '<article><h2>Proaktív feladatok</h2><p>Élő lekérdezés a HA nyilvántartásából. A kézbesítés elküldése nem bizonyítja az átvételt.</p>',
             '<nav>' + " · ".join('<strong>%s</strong>' % h(LABELS[key]) if status == key else
                  '<a href="%s">%s</a>' % (h(page_link(entry, key)), h(LABELS[key]))
                  for key in ("active", "history", "all")) + '</nav>',
             '<p>Állapot: ' + " · ".join('<a href="%s">%s</a>' % (h(page_link(entry, key)), h(label))
                   for key, label in LABELS.items() if key not in ("active", "history", "all")
                   and (status != "active" or key not in TERMINAL)
                   and (status != "history" or key in TERMINAL or key == "triggered")) + '</p>',
             '<p>%s – %s találat</p></article>' % (h(LABELS[status]), h(total))]
    for task in page["tasks"]:
        state = task["status"]
        trigger = task["trigger"]
        mode = "Teszt (nincs kézbesítés)" if not task.get("deliver_enabled") else (
            "Hangos kérdés" if task.get("start_conversation") else
            ("Telefon + otthon elsődleges bemondás" if trigger["type"] == "travel" or task.get("phone_and_primary") is True else "Hangos bemondás") if task.get("allow_shared_voice") else "Telefon")
        parts.append('<article><h3>%s</h3><p><strong>%s</strong> · %s · %s</p><p>%s</p>' %
                     (h(task["message"]), h(LABELS.get(state, state)), h(task.get("recipient_name") or task.get("recipient") or "Nincs címzett"),
                      h(mode), h(trigger_text(trigger, task.get("local_time")))))
        if task.get("closed_local"):
            parts.append('<p>Lezárva: %s</p>' % h(task["closed_local"]))
        if task.get("travel_plan") and "travel_minutes" in task["travel_plan"]:
            parts.append('<p>Waze: %s perc</p>' % h(task["travel_plan"]["travel_minutes"]))
        report = task.get("delivery_report")
        if report:
            parts.append('<details><summary>Kézbesítési részletek</summary><p>Kiküldésre átadott szöveg: %s</p>' % h(report["message"]))
            for attempt in report["attempts"]:
                channel = "Telefon" if attempt["channel"] == "phone" else "Hangasszisztens"
                result = "Szolgáltatás elfogadta" if attempt["status"] == "submitted" else "Bizonytalan eredmény"
                parts.append('<p>%s · %s · %s · %s</p>' % (h(channel), h(attempt["target"]), h(result), h(attempt["at"])))
            parts.append('</details>')
        elif state in ("submitted", "acknowledged", "delivery_unknown"):
            parts.append('<p>Részletes kézbesítési napló nem áll rendelkezésre.</p>')
        if task.get("snooze_count"):
            parts.append('<p>Halasztások: %s</p>' % h(task["snooze_count"]))
        if task.get("acknowledged_at"):
            parts.append('<p>Nyugtázás: %s</p>' % h(task["acknowledged_at"]))
        if state == "pending":
            parts.append('<details><summary>Szerkesztés</summary>' + form_start(entry, task, csrf, "edit"))
            parts.append('<label>Üzenet<textarea name="message" maxlength="500" required>%s</textarea></label>' % h(task["message"]))
            if trigger["type"] == "time":
                parts.append('<label>Új időpont (%s; üresen hagyva változatlan)<input type="datetime-local" name="at"></label>' % h(page["time_zone"]))
            parts.append('<button type="submit">Módosítás mentése</button></form></details>')
        for action, label in (("cancel", "Visszavonás"), ("acknowledge", "Kézi nyugtázás"), ("delete", "Végleges törlés")):
            allowed = (action == "cancel" and state in ("pending", "triggered") or
                       action == "acknowledge" and state == "submitted" or
                       action == "delete" and (state in TERMINAL or (state == "triggered" and task.get("deliver_enabled") is not True)))
            if allowed:
                parts.append(form_start(entry, task, csrf, action) +
                    '<label><input type="checkbox" name="confirm" value="1" required style="width:auto"> Megerősítem: %s</label> <button type="submit">%s</button></form>' % (label, label))
        parts.append('</article>')
    if not page["tasks"]:
        parts.append('<article>Nincs ilyen feladat.</article>')
    parts.append('<nav>')
    if offset:
        parts.append('<a href="%s">Előző oldal</a> ' % h(page_link(entry, status, max(0, offset - 10))))
    if offset + 10 < total:
        parts.append('<a href="%s">Következő oldal</a>' % h(page_link(entry, status, offset + 10)))
    parts.append('</nav>')
    return "".join(parts)


def parse_task_form(form):
    required = {"entry", "task_id", "revision", "csrf", "action"}
    if not required <= set(form) or any(len(form.getall(k)) != 1 for k in form):
        raise ValueError("Invalid form")
    entry, task_id, rev, action = (form[k] for k in ("entry", "task_id", "revision", "action"))
    if not re.fullmatch(r"[a-zA-Z0-9_-]{1,80}", entry) or not re.fullmatch(r"[a-f0-9]{32}", task_id) or not re.fullmatch(r"[a-f0-9]{64}", rev):
        raise ValueError("Invalid identifiers")
    payload = {"task_id": task_id, "revision": rev, "action": action}
    if action == "edit":
        if set(form) - required - {"message", "at"} or not 0 < len(form.get("message", "").strip()) <= 500:
            raise ValueError("Invalid edit")
        payload["message"] = form["message"]
        if form.get("at", "").strip():
            at = form["at"].strip()
            if not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}", at):
                raise ValueError("Invalid local time")
            payload["at"] = at
    elif action in ("cancel", "acknowledge", "delete"):
        if set(form) != required | {"confirm"} or form["confirm"] != "1":
            raise ValueError("Confirmation required")
    else:
        raise ValueError("Unknown action")
    return entry, payload
