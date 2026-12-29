"""Verify the targets of native Assist actions after the upstream model selects them."""
import re

from .calendar_ranges import normalize_title

_SWITCH = {"HassTurnOn", "HassTurnOff", "HassToggle", "HassLightSet"}
_READ = {"HassGetState", "GetEntityState", "GetLiveContext", "render_template"}
_TARGETS = ("area", "floor", "name", "entity_id", "device_id", "label_id")
_ALL = re.compile(r"\b(?:minden|osszes|all)\b")
_REFER_BACK = re.compile(r"\b(?:mindet|osszeset|oket|azokat|them)\b")
_TARGET_KEYS = {"area_id": "area", "floor_id": "floor"}
_GENERIC_NAMES = {"light", "lights", "lampa", "lampak", "vilagitas", "switch", "kapcsolo"}


def named_target(label, utterance):
    if not isinstance(label, str):
        return False
    name = re.escape(normalize_title(label))
    suffix = r"(?:ban|ben|ba|be|on|en|t|ot|et|at|nak|nek|rol|tol|bol|ra|re|hoz|hez|val|vel)?"
    return bool(name and re.search(rf"(?<!\w){name}{suffix}(?!\w)", utterance))


def _intent(tool):
    nested = getattr(tool, "tool", tool)
    return getattr(nested, "intent_type", None) or nested.name.rsplit("__", 1)[-1]


def guarded_tool(tool):
    return _intent(tool) in _SWITCH | _READ | {"call_action"}


def action_scope(tool, args):
    kind = _intent(tool)
    if kind != "call_action":
        return kind, args
    domain, _, action = str(args.get("action", "")).partition(".")
    kind = {"turn_on": "HassTurnOn", "turn_off": "HassTurnOff", "toggle": "HassToggle"}.get(action)
    if kind is None or domain not in {"light", "switch", "fan", "homeassistant"}:
        return "", {}
    targets = {}
    for fields in (args.get("target"), args.get("data")):
        if isinstance(fields, dict):
            targets.update({_TARGET_KEYS.get(key, key): value for key, value in fields.items()
                            if key in _TARGET_KEYS or key in _TARGETS})
    return kind, targets


def target_question(tool, args, text, *, origin=(), aliases=None, temperature=False, previous=()):
    """Return a clarification only if the selected operation lacks target evidence."""
    kind, args = action_scope(tool, args)
    if kind not in _SWITCH and not (kind in _READ and temperature):
        return None
    language = normalize_title(text)
    slots = {key: value for key, value in args.items() if key in _TARGETS and value}
    aliases = aliases or {}
    if kind in _SWITCH and slots and _REFER_BACK.search(language):
        requested = target_values(slots)
        if requested and requested.issubset(previous):
            return None
    for key, value in slots.items():
        labels = (value,) if isinstance(value, str) else value if isinstance(value, (list, tuple)) else ()
        if (key == "name" and kind in _SWITCH and not origin and not {"area", "floor", "entity_id"}.intersection(slots)
                and any(isinstance(label, str) and normalize_title(label) in _GENERIC_NAMES for label in labels)):
            break
        if not labels or not all(isinstance(label, str) and (
            any(named_target(alias, language) for alias in aliases.get((key, label), (label,)))
            or (key == "area" and set(aliases.get((key, label), (label,))).intersection(origin))
        ) for label in labels):
            break
    else:
        if slots or (_intent(tool) != "call_action" and
                     (origin or (kind in _SWITCH and _ALL.search(language)))):
            return None
    if kind in _READ:
        return "Hol szeretnéd tudni a hőmérsékletet?"
    return "Hol kapcsoljam fel?" if kind == "HassTurnOn" else "Melyik eszközre vagy helyiségre gondolsz?"


def target_values(args):
    return {(key, normalize_title(value)) for key, raw in args.items() if key in _TARGETS
            for value in ((raw,) if isinstance(raw, str) else raw if isinstance(raw, (list, tuple)) else ())
            if isinstance(value, str) and value}


def _context(hass, context, args):
    from homeassistant.helpers import area_registry, device_registry, entity_registry, floor_registry

    areas = area_registry.async_get(hass)
    devices = device_registry.async_get(hass)
    entities = entity_registry.async_get(hass)
    floors = floor_registry.async_get(hass)

    def labels(entry, entry_id):
        return tuple(filter(None, (entry_id, entry.name, *getattr(entry, "aliases", ())))) if entry else ()

    def area_names(key):
        area = areas.async_get_area(key) if key else None
        return labels(area, key)

    def effective_area(record):
        device = devices.async_get(record.device_id) if record and record.device_id else None
        return (record.area_id if record else None) or (
            device_registry.async_get_effective_area_id(hass, device) if device else None)

    device = devices.async_get(context.device_id) if context.device_id else None
    origin = area_names(device_registry.async_get_effective_area_id(hass, device)) if device else ()
    selected_areas = args.get("area", ())
    selected_areas = (selected_areas,) if isinstance(selected_areas, str) else selected_areas
    selected_areas = {normalize_title(name) for name in selected_areas or () if isinstance(name, str)}
    scoped_areas = {entry.id for entry in areas.async_list_areas()
                    if selected_areas.intersection(map(normalize_title, area_names(entry.id)))}
    alias_index = {}
    for key, values in args.items():
        if key not in _TARGETS:
            continue
        for value in (values,) if isinstance(values, str) else values if isinstance(values, (list, tuple)) else ():
            if not isinstance(value, str):
                continue
            names = {value}
            if key == "area":
                for area in areas.async_list_areas():
                    known = labels(area, area.id)
                    if normalize_title(value) in map(normalize_title, known):
                        names.update(known)
            elif key == "floor":
                for floor in floors.async_list_floors():
                    known = labels(floor, floor.floor_id)
                    if normalize_title(value) in map(normalize_title, known):
                        names.update(known)
            elif key == "entity_id":
                record = entities.async_get(value)
                if record:
                    if (state := hass.states.get(value)) and state.name:
                        names.add(state.name)
                    names.update(record.aliases)
                    names.update(area_names(effective_area(record)))
            elif key == "name":
                matching = []
                for state in hass.states.async_all():
                    if not state.name or normalize_title(state.name) != normalize_title(value):
                        continue
                    record = entities.async_get(state.entity_id)
                    if record and (not scoped_areas or effective_area(record) in scoped_areas):
                        matching.append(record)
                if len(matching) == 1:
                    record = matching[0]
                    names.update(record.aliases)
                    names.update(area_names(effective_area(record)))
            elif key == "device_id":
                record = devices.async_get(value)
                if record:
                    names.update(filter(None, (record.name_by_user, record.name)))
                    names.update(area_names(device_registry.async_get_effective_area_id(hass, record)))
            alias_index[(key, value)] = names
    return origin, alias_index


class VerifiedTarget:
    def __init__(self, tool, text, turn, previous=()):
        self.tool = tool
        self.text = text
        self.turn = turn
        self.previous = frozenset(previous)
        self.description = (
            f"{tool.description} Act or read a scoped device only with an explicit target or its real "
            "device-area context. If missing, ask one short question, retain the original task and "
            "wait for the reply. A device search or a previous unrelated area does not select a target."
        )

    def __getattr__(self, name):
        return getattr(self.tool, name)

    async def async_call(self, hass, tool_input, context):
        from homeassistant.helpers.llm import ToolResult

        args = tool_input.tool_args
        kind, scoped = action_scope(self.tool, args)
        if kind not in _SWITCH | _READ:
            return await self.tool.async_call(hass, tool_input, context)
        temperature = args.get("device_class") == "temperature" or "temperature" in str(args.get("domain", ""))
        if kind in _READ and not temperature:
            temperature = bool(re.search(r"\b(?:fok|homerseklet\w*|temperature)\b", normalize_title(self.text)))
        if kind in _READ and not temperature:
            return await self.tool.async_call(hass, tool_input, context)
        origin, aliases = _context(hass, context, scoped)
        question = target_question(self.tool, args, self.text, origin=origin, aliases=aliases,
                                   temperature=temperature, previous=self.previous)
        if question:
            if self.turn is not None:
                self.turn["target_clarification"] = question
            return ToolResult(data={"status": "clarification_required", "message": question}, error=True)
        result = await self.tool.async_call(hass, tool_input, context)
        data = getattr(result, "data", None)
        if (kind in _SWITCH and self.turn is not None and not getattr(result, "error", True)
                and isinstance(data, dict) and (data.get("success") is True
                                                or data.get("response_type") == "action_done")):
            verified = self.turn.setdefault("verified_device_targets", set())
            verified.update(value for value in target_values(scoped) if value[0] == "entity_id")
            for entry in (data.get("data") or {}).get("success", ()):
                if isinstance(entry, dict) and entry.get("type") == "entity" and isinstance(entry.get("id"), str):
                    verified.add(("entity_id", normalize_title(entry["id"])))
        return result
