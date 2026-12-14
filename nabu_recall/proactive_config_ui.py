"""APP configuration form; server-rendered, no browser token or JavaScript."""
from html import escape
import re

FLAGS = {
    "proactive_enabled": "Proaktív működés",
    "proactive_delivery_enabled": "Tényleges kézbesítés",
    "proactive_waze_enabled": "Waze Travel Intelligence",
    "proactive_conversation_enabled": "Kezdeményezett párbeszéd",
    "proactive_voice_both": "Kifejezetten kért egyszerű bemondás minden kijelölt hangasszisztensen",
    "proactive_travel_voice": "Új utazási emlékeztetők: telefon és otthon elsődleges hangasszisztens",
}
NOT_SELECTED = "__none__"


def h(value):
    return escape(str(value), quote=True)


def options_html(choices, selected, empty_label=None, empty_value=""):
    items = []
    if empty_label is not None:
        items.append({"id": empty_value, "name": empty_label})
    items.extend(choices)
    known = {item["id"] for item in items}
    for key in selected:
        if key not in known:
            items.append({"id": key, "name": key + " (nem elérhető)"})
    return "".join('<option value="%s"%s>%s</option>' %
                   (h(item["id"]), " selected" if item["id"] in selected else "", h(item["name"]))
                   for item in items)


def render_editor(entry, config, csrf):
    values, choices = config["values"], config["choices"]
    parts = ['<nav><a href="./proactive">Proactive Intelligence</a></nav>',
             '<article><h2>Proaktív beállítások</h2><p>A mentés közvetlenül a HA integráció beállításait módosítja.</p>',
             '<form class="approvals" action="./proactive-save" method="post">',
             '<input type="hidden" name="entry" value="%s"><input type="hidden" name="revision" value="%s"><input type="hidden" name="csrf" value="%s">' %
             (h(entry), h(config["revision"]), h(csrf))]
    for key, label in FLAGS.items():
        parts.append('<p><label><input style="width:auto" type="checkbox" name="%s" value="1"%s> %s</label></p>' %
                     (h(key), " checked" if values.get(key) else "", h(label)))
    parts.append('<h3>Emlékeztetők előzményei</h3><p><label>Megőrzési idő<br><select name="proactive_history_days">%s</select></label></p>' %
                 options_html([{"id": str(days), "name": f"{days} nap" if days else "Nincs automatikus törlés"}
                               for days in (7, 14, 30, 45, 90, 0)], [str(values.get("proactive_history_days", 14))]))
    parts.append('<p>A lezárástól számítva; az aktív feladatokat a karbantartás nem törli.</p>')
    parts.append('<h3>Hangasszisztensek</h3>')
    satellites = values["proactive_satellites"]
    parts.append('<p><label>Engedélyezett eszközök<br><select name="satellites" multiple size="5" style="width:100%%">%s</select></label></p>' %
                 options_html(choices["assist_satellite"], satellites))
    parts.append('<p><label>Elsődleges hangasszisztens<br><select name="primary" style="width:100%%">%s</select></label></p>' %
                 options_html(choices["assist_satellite"], satellites[:1] or [""], "Nincs kijelölve"))
    for key, label in (("proactive_voice_start", "Bemondás kezdete"), ("proactive_voice_end", "Bemondás vége")):
        parts.append('<p><label>%s<input type="time" name="%s" value="%s" required></label></p>' % (h(label), h(key), h(values[key])))
    parts.append('<h3>Telefonos értesítések</h3><p>Csak a kiválasztott személy saját telefonjának Notify entitását rendeld hozzá. Nincs automatikus tulajdonos-felismerés.</p>')
    mapping = values["proactive_recipients"]
    people = list(choices["person"])
    known = {item["id"] for item in people}
    people.extend({"id": p, "name": p + " (nem elérhető)"} for p in mapping if p not in known)
    notify_choices = [{"id": "", "name": "Címzett, telefon nélkül"}] + choices["notify"]
    for item in people:
        person = item["id"]
        selected = mapping.get(person, NOT_SELECTED)
        parts.append('<p><label>%s<br><select name="recipient:%s" style="width:100%%">%s</select></label></p>' %
                     (h(item["name"]), h(person), options_html(notify_choices, [selected], "Nem címzett", NOT_SELECTED)))
    parts.append('<h3>Proaktív naptárak</h3><p><label>Kiválasztott naptárak<br><select name="calendars" multiple size="5" style="width:100%%">%s</select></label></p>' %
                 options_html(choices["calendar"], values["proactive_calendars"]))
    parts.append('<h3>Utazási alapértékek</h3>')
    for key, label in (("proactive_preparation", "Készülődés (perc)"), ("proactive_arrival_buffer", "Érkezési tartalék (perc)")):
        parts.append('<p><label>%s<input type="number" min="0" max="120" step="1" name="%s" value="%s" required></label></p>' % (h(label), h(key), h(values[key])))
    parts.append('<p><label><input style="width:auto" type="checkbox" name="confirm" value="1" required> Ellenőriztem a címzetteket és a beállításokat.</label></p>'
                 '<p class="warn">Értesítési célpont módosítása előtt kapcsold ki a tényleges kézbesítést. Az új célpontok ellenőrzése után külön mentéssel engedélyezhető.</p>'
                 '<button type="submit">Mentés a Home Assistantba</button></form></article>')
    return "".join(parts)


def parse_form(form):
    if form.get("confirm") != "1":
        raise ValueError("Confirmation required")
    entry, revision = form.get("entry"), form.get("revision")
    if not isinstance(entry, str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,80}", entry):
        raise ValueError("Invalid entry")
    if not isinstance(revision, str) or not re.fullmatch(r"[0-9a-f]{64}", revision):
        raise ValueError("Invalid revision")
    keys = set(form)
    fixed = set(FLAGS) | {"entry", "revision", "csrf", "confirm", "satellites", "primary", "calendars",
                          "proactive_voice_start", "proactive_voice_end",
                          "proactive_preparation", "proactive_arrival_buffer", "proactive_history_days"}
    if any(key not in fixed and not key.startswith("recipient:person.") for key in keys):
        raise ValueError("Unexpected field")
    if any(len(form.getall(key)) != 1 for key in keys - {"satellites", "calendars"}):
        raise ValueError("Duplicate field")
    values = {key: form.get(key) == "1" for key in FLAGS}
    for key in FLAGS:
        if key in form and form[key] != "1":
            raise ValueError("Invalid switch")
    for key in ("proactive_voice_start", "proactive_voice_end"):
        values[key] = form[key]
    for key in ("proactive_preparation", "proactive_arrival_buffer"):
        values[key] = int(form[key])
    values["proactive_history_days"] = int(form.get("proactive_history_days", "14"))
    if values["proactive_history_days"] not in (0, 7, 14, 30, 45, 90):
        raise ValueError("Invalid history retention")
    satellites = list(form.getall("satellites", []))
    primary = form.get("primary", "")
    if primary:
        if primary not in satellites:
            raise ValueError("Primary must be selected")
        satellites = [primary] + [item for item in satellites if item != primary]
    values["proactive_satellites"] = satellites
    values["proactive_calendars"] = list(form.getall("calendars", []))
    values["proactive_recipients"] = {key.removeprefix("recipient:"): form[key]
                                      for key in keys if key.startswith("recipient:") and form[key] != NOT_SELECTED}
    return entry, revision, values
