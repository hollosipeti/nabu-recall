"""Native Home Assistant forms for Agenda settings shared by the installation."""
from copy import deepcopy
from uuid import uuid4

import voluptuous as vol
from homeassistant.helpers import entity_registry, selector

from .. import AGENDA_OPTIONS, AGENDA_OWNER
from .model import AgendaError, configuration
from .providers import Mobile

_REGIONS = ("eu", "us", "na", "il", "au")


def pick(options, *, multiple=False):
    return selector.SelectSelector(selector.SelectSelectorConfig(
        options=[{"value": value, "label": label} for value, label in options.items()],
        multiple=multiple, mode=selector.SelectSelectorMode.DROPDOWN,
    ))


def entity(domain, *, multiple=False):
    return selector.EntitySelector(selector.EntitySelectorConfig(
        filter=[{"domain": domain}], multiple=multiple,
    ))


class AgendaOptions:
    """Mix in to the existing native options flow."""

    def agenda_owner(self):
        return self.hass.data.get(AGENDA_OWNER) == self.config_entry.entry_id

    def _record(self):
        return deepcopy(self.config_entry.options.get(AGENDA_OPTIONS, {"enabled": False, "config": {}}))

    def _form(self, step, fields, current=None, error=None):
        schema = self.add_suggested_values_to_schema(vol.Schema(fields), current or {})
        return self.async_show_form(step_id=step, data_schema=schema,
                                    errors={"base": error} if error else {})

    def _save(self, record):
        configuration(record["config"])
        return self.async_create_entry(title="", data={
            **self.config_entry.options, AGENDA_OPTIONS: record,
        })

    async def async_step_agenda(self, user_input=None):
        if not self.agenda_owner():
            return self.async_abort(reason="agenda_other_entry")
        return self.async_show_menu(step_id="agenda", menu_options=[
            "agenda_general", "agenda_people", "agenda_locations", "agenda_test_phone",
        ])

    def _records_selector(self, kind, records):
        label = "Személy" if kind == "people" else "Helyszín"
        existing = {"": "Új " + label.lower(), **{
            key: row["name"] if isinstance(row, dict) else row for key, row in records.items()
        }}
        common = {
            "id": {"label": "Meglévő " + label.lower(), "selector": pick(existing)},
            "name": {"label": "Név", "required": True, "selector": selector.TextSelector()},
        }
        if kind == "people":
            common.update({
                "person_entity": {"label": "Személy entitás", "selector": entity("person")},
                "device_tracker": {"label": "Telefon helyzete", "selector": entity("device_tracker")},
                "notification_targets": {"label": "Értesítési célok", "selector": pick(
                    self._phones(value for row in records.values()
                                 for value in row.get("notification_targets", [])), multiple=True)},
            })
        else:
            common["waze_destination"] = {"label": "Waze-cím", "selector": selector.TextSelector()}
        return selector.ObjectSelector(selector.ObjectSelectorConfig(
            fields=common, multiple=True, label_field="name",
        ))

    @staticmethod
    def _update_records(raw, kind, rows):
        previous = raw.get(kind, {})
        updated = {}
        for row in rows:
            key = row.get("id") or uuid4().hex
            if (row.get("id") and key not in previous) or key in updated:
                raise AgendaError("invalid_config_id")
            updated[key] = {field: value for field, value in row.items() if field != "id"}
        raw[kind] = updated
        if kind == "locations" and (simulation := raw.get("simulation")):
            simulation["positions"] = {key: value for key, value in simulation.get("positions", {}).items()
                                       if value in updated}
            simulation["travel_times"] = [route for route in simulation.get("travel_times", [])
                                          if route["origin_id"] in updated and route["destination_id"] in updated]

    async def async_step_agenda_general(self, user_input=None):
        record = self._record()
        raw = record["config"]
        waze = raw.get("waze", {})
        current = {"enabled": record["enabled"], "allow_assist": raw.get("allow_assist", False),
                   "calendars": raw.get("calendars", []),
                   "travel": "waze" if waze else "simulation" if "simulation" in raw else "off",
                   "region": waze.get("region", "eu"),
                   "position_max_age_minutes": waze.get("position_max_age_minutes", 60),
                   "notifications": raw.get("notifications", False)}
        modes = {"off": "Off", "waze": "Waze"}
        if "simulation" in raw:
            modes["simulation"] = "Existing simulation"
        fields = {
            vol.Required("enabled", default=current["enabled"]): selector.BooleanSelector(),
            vol.Required("allow_assist", default=current["allow_assist"]): selector.BooleanSelector(),
            vol.Optional("calendars", default=[]): entity("calendar", multiple=True),
            vol.Required("travel", default=current["travel"]): selector.SelectSelector(
                selector.SelectSelectorConfig(options=list(modes), translation_key="agenda_travel",
                                              mode=selector.SelectSelectorMode.DROPDOWN)),
            vol.Required("region", default=current["region"]): selector.SelectSelector(
                selector.SelectSelectorConfig(options=list(_REGIONS), translation_key="agenda_region",
                                              mode=selector.SelectSelectorMode.DROPDOWN)),
            vol.Required("position_max_age_minutes", default=current["position_max_age_minutes"]):
                selector.NumberSelector(selector.NumberSelectorConfig(
                    min=1, max=1440, step=1, mode=selector.NumberSelectorMode.BOX)),
            vol.Required("notifications", default=current["notifications"]): selector.BooleanSelector(),
        }
        for key in ("people", "locations"):
            records = raw.get(key, {})
            current[key] = [{"id": uid, **(row if isinstance(row, dict) else {"name": row})}
                            for uid, row in records.items()]
            fields[vol.Optional(key)] = self._records_selector(key, records)
        color_rows = [{"calendar": key, "rgb": value} for key, value in raw.get("colors", {}).items()]
        current["colors"] = color_rows
        fields[vol.Optional("colors")] = selector.ObjectSelector(selector.ObjectSelectorConfig(
            fields={
                "calendar": {"label": "Naptár", "required": True, "selector": entity("calendar")},
                "rgb": {"label": "Szín, ha a HA nem ad meg színt", "required": True,
                        "selector": selector.ColorRGBSelector()},
            }, multiple=True, label_field="calendar",
        ))
        error = None
        if user_input is not None:
            current.update(user_input)
            record["enabled"] = user_input["enabled"]
            raw["allow_assist"] = user_input["allow_assist"]
            raw["calendars"] = user_input.get("calendars", [])
            raw["notifications"] = user_input["notifications"]
            if user_input["travel"] == "waze":
                raw["waze"] = {"region": user_input["region"],
                               "position_max_age_minutes": int(user_input["position_max_age_minutes"])}
                raw.pop("simulation", None)
            else:
                raw.pop("waze", None)
                if user_input["travel"] != "simulation":
                    raw.pop("simulation", None)
            try:
                for key in ("people", "locations"):
                    if key in user_input:
                        self._update_records(raw, key, user_input[key])
                if "colors" in user_input:
                    raw["colors"] = {row["calendar"]: row["rgb"] for row in user_input["colors"]}
                    if len(raw["colors"]) != len(user_input["colors"]):
                        raise AgendaError("duplicate_calendar_color")
                return self._save(record)
            except AgendaError as exc:
                error = "agenda_waze_required" if str(exc) == "notifications_require_waze" else "agenda_invalid"
        return self._form("agenda_general", fields, current, error)

    async def async_step_agenda_people(self, user_input=None):
        return self._collection_menu("people", "agenda_people", "agenda_person_add", "agenda_person_select")

    async def async_step_agenda_locations(self, user_input=None):
        return self._collection_menu("locations", "agenda_locations", "agenda_location_add", "agenda_location_select")

    def _collection_menu(self, key, step, create, select):
        return self.async_show_menu(step_id=step, menu_options=[
            create, *([select] if self._record()["config"].get(key) else []),
        ])

    async def _select(self, kind, step, next_step, user_input):
        rows = self._record()["config"].get(kind, {})
        if user_input is not None and user_input["item"] in rows:
            self._selected = user_input["item"]
            return await next_step()
        if not rows:
            return self.async_abort(reason="agenda_item_missing")
        labels = {key: value["name"] if isinstance(value, dict) else value for key, value in rows.items()}
        return self._form(step, {vol.Required("item"): pick(labels)})

    async def async_step_agenda_person_select(self, user_input=None):
        return await self._select("people", "agenda_person_select", self.async_step_agenda_person_actions, user_input)

    async def async_step_agenda_location_select(self, user_input=None):
        return await self._select("locations", "agenda_location_select", self.async_step_agenda_location_actions, user_input)

    async def async_step_agenda_person_actions(self, user_input=None):
        return self.async_show_menu(step_id="agenda_person_actions", menu_options=[
            "agenda_person_edit", "agenda_person_delete",
        ])

    async def async_step_agenda_location_actions(self, user_input=None):
        return self.async_show_menu(step_id="agenda_location_actions", menu_options=[
            "agenda_location_edit", "agenda_location_delete",
        ])

    async def async_step_agenda_person_add(self, user_input=None):
        return self._person(None, user_input, "agenda_person_add")

    async def async_step_agenda_person_edit(self, user_input=None):
        return self._person(self._selected, user_input, "agenda_person_edit")

    def _person(self, selected, user_input, step):
        record = self._record()
        people = record["config"].setdefault("people", {})
        if selected and selected not in people:
            return self.async_abort(reason="agenda_item_missing")
        current = people.get(selected, {})
        targets = self._phones(current.get("notification_targets", []))
        fields = {
            vol.Required("name"): selector.TextSelector(),
            vol.Optional("person_entity"): entity("person"),
            vol.Optional("device_tracker"): entity("device_tracker"),
        }
        if targets:
            fields[vol.Optional("notification_targets", default=[])] = pick(targets, multiple=True)
        error = None
        if user_input is not None:
            current = {key: value for key, value in user_input.items() if value is not None}
            people[selected or uuid4().hex] = current
            try:
                return self._save(record)
            except AgendaError:
                error = "agenda_invalid"
        return self._form(step, fields, {k: v for k, v in current.items() if v is not None}, error)

    async def async_step_agenda_location_add(self, user_input=None):
        return self._location(None, user_input, "agenda_location_add")

    async def async_step_agenda_location_edit(self, user_input=None):
        return self._location(self._selected, user_input, "agenda_location_edit")

    def _location(self, selected, user_input, step):
        record = self._record()
        locations = record["config"].setdefault("locations", {})
        if selected and selected not in locations:
            return self.async_abort(reason="agenda_item_missing")
        saved = locations.get(selected, {})
        if isinstance(saved, str):
            saved = {"name": saved}
        destination = saved.get("waze_destination", "")
        current = {"name": saved.get("name", "")}
        current["zone" if destination.startswith("zone.") else "address"] = destination
        fields = {
            vol.Required("name"): selector.TextSelector(),
            vol.Optional("zone"): entity("zone"),
            vol.Optional("address"): selector.TextSelector(),
        }
        error = None
        if user_input is not None:
            current = user_input
            value = user_input.get("zone") or user_input.get("address", "").strip()
            data = {"name": user_input["name"]}
            if value:
                data["waze_destination"] = value
            locations[selected or uuid4().hex] = data
            try:
                return self._save(record)
            except AgendaError:
                error = "agenda_invalid"
        return self._form(step, fields, current, error)

    async def async_step_agenda_person_delete(self, user_input=None):
        return self._delete("people", "agenda_person_delete", user_input)

    async def async_step_agenda_location_delete(self, user_input=None):
        return self._delete("locations", "agenda_location_delete", user_input)

    def _delete(self, kind, step, user_input):
        record = self._record()
        raw = record["config"]
        current = raw.get(kind, {})
        if self._selected not in current:
            return self.async_abort(reason="agenda_item_missing")
        if user_input is None:
            return self._form(step, {vol.Required("confirm", default=False): selector.BooleanSelector()})
        if not user_input["confirm"]:
            return self.async_abort(reason="agenda_cancelled")
        del current[self._selected]
        if kind == "locations" and (simulation := raw.get("simulation")):
            simulation["positions"] = {key: value for key, value in simulation.get("positions", {}).items()
                                       if value != self._selected}
            simulation["travel_times"] = [route for route in simulation.get("travel_times", [])
                                          if self._selected not in (route["origin_id"], route["destination_id"])]
        return self._save(record)

    def _phones(self, saved=()):
        phones = {value: value for value in saved}
        for entry in entity_registry.async_get(self.hass).entities.values():
            if entry.domain == "notify" and entry.platform == "mobile_app" and not entry.disabled:
                state = self.hass.states.get(entry.entity_id)
                phones[entry.entity_id] = state.name if state else entry.name or entry.original_name or entry.entity_id
        for service in self.hass.services.async_services().get("notify", {}):
            if service.startswith("mobile_app_"):
                target = f"notify.{service}"
                phones.setdefault(target, service.removeprefix("mobile_app_").replace("_", " ").title())
        return phones

    async def async_step_agenda_test_phone(self, user_input=None):
        targets = self._phones()
        if not targets:
            return self.async_abort(reason="agenda_no_phones")
        error = None
        if user_input is not None:
            target = user_input["phone"]
            mobile = Mobile(self.hass)
            if target not in targets or not mobile.available(target):
                error = "agenda_phone_unavailable"
            else:
                try:
                    await mobile.async_send(target, "Nabu Recall Agenda próbaértesítés")
                except (OSError, RuntimeError, TimeoutError):
                    error = "agenda_phone_failed"
                else:
                    return self.async_abort(reason="agenda_phone_sent")
        return self._form("agenda_test_phone", {vol.Required("phone"): pick(targets)}, user_input, error)
