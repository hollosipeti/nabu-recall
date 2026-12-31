"""Verify the targets of native Assist actions after the upstream model selects them."""
import re
from dataclasses import replace

from .calendar_ranges import normalize_title

_SWITCH = {"HassTurnOn", "HassTurnOff", "HassToggle", "HassLightSet"}
_READ = {"HassGetState", "GetEntityState", "GetLiveContext", "render_template"}
_TARGETS = ("area", "floor", "name", "entity_id", "device_id", "label_id")
_ALL = re.compile(r"\b(?:minden|osszes|all)\b")
_EXCEPT = re.compile(r"\b(?:kiveve|except)\b")
_NEGATED = re.compile(r"\b(?:ne|nem|nelkul|kihagyva|without|not)\b")
_PLURAL_LIGHT = re.compile(r"\b(?:lampakat|lights)\b")
_BOTH = re.compile(r"\b(?:mindket\w*|both)\b")
_LIGHTING = re.compile(r"\b(?:vilagitas(?:t|sal)?|lighting)\b")
_REFER_BACK = re.compile(r"\b(?:mindet|osszeset|oket|azokat|them)\b")
_ALL_OFFERED = re.compile(r"(?:mindet|(?:az )?osszeset|mindkettot)(?:,? kerlek)?[.! ]*")
_TARGET_KEYS = {"area_id": "area", "floor_id": "floor"}
_GENERIC_NAMES = {"light", "lights", "lampa", "lampak", "vilagitas", "switch", "kapcsolo"}
_LAMP = re.compile(r"\b(?:lampa\w*|vilagitas\w*|lights?|lamps?)\b")
_TARGET_SUFFIX = r"(?:ban|ben|ba|be|on|en|(?<=[aeiou])n|t|ot|et|at|nak|nek|rol|tol|bol|ra|re|hoz|hez|val|vel)?"
_AREA_SUFFIX = _TARGET_SUFFIX.replace("vel)", "vel|i)")


def named_target(label, utterance):
    if not isinstance(label, str):
        return False
    name = re.escape(normalize_title(label))
    return bool(name and re.search(rf"(?<!\w){name}{_TARGET_SUFFIX}(?!\w)", utterance))


def area_mentions(area_labels, utterance):
    """Resolve an inflected or shortened registered name across all areas."""
    exact, shortened = {}, {}
    for area, labels in area_labels.items():
        for label in labels:
            name = normalize_title(label)
            if not name:
                continue
            for match in re.finditer(rf"(?<!\w){re.escape(name)}{_AREA_SUFFIX}(?!\w)", utterance):
                exact.setdefault(match.span(), set()).add(area)
            qualifier, space, head = name.rpartition(" ")
            if not space or len(head) < 8:
                continue
            # Keep the entire qualifier and at least five letters of the head.
            stems = "|".join(re.escape(head[:size]) for size in range(len(head) - 3, 4, -1))
            for match in re.finditer(rf"(?<!\w){re.escape(qualifier)} (?:{stems}){_AREA_SUFFIX}(?!\w)", utterance):
                shortened.setdefault(match.span(), set()).add(area)
    matches = {**shortened, **exact}
    longest = [areas for (start, end), areas in matches.items()
               if not any(left <= start and end <= right and (start, end) != (left, right)
                          for left, right in matches)]
    return ({area for areas in longest if len(areas) == 1 for area in areas},
            any(len(areas) > 1 for areas in longest))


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


def _registered_light_rooms(known, floor_rooms, text):
    """Expand registered levels, with explicit room exclusions checked separately."""
    affirmative, *exclusion = _EXCEPT.split(normalize_title(text), maxsplit=1)

    def rooms(part):
        mentions, ambiguous = area_mentions(known, part)
        return set().union(*(floor_rooms[key] if is_floor else {key} for is_floor, key in mentions)), ambiguous

    included, ambiguous = rooms(affirmative)
    head, *clauses = re.split(r"[,;.!?]", affirmative)
    if _NEGATED.search(head):
        return set(), True
    for clause in clauses:
        if _NEGATED.search(clause) and (any(rooms(clause)) or not re.match(r"\s*(?:mert|hiszen|because)\b", clause)):
            return set(), True
    if not exclusion:
        return included, ambiguous
    excluded, unclear = rooms(exclusion[0])
    if not included or not excluded or unclear or _NEGATED.search(exclusion[0]):
        return set(), True
    remaining = included - excluded
    return remaining, ambiguous or not remaining


async def _context(hass, context, args, text="", *, light=False, pending_rooms=()):
    from homeassistant.helpers import area_registry, device_registry, entity_registry, floor_registry, intent

    areas = area_registry.async_get(hass)
    devices = device_registry.async_get(hass)
    entities = entity_registry.async_get(hass)
    floors = floor_registry.async_get(hass)

    def labels(entry, entry_id):
        return tuple(name for name in (entry_id, entry.name, *getattr(entry, "aliases", ()))
                     if isinstance(name, str) and name) if entry else ()

    def area_names(key):
        area = areas.async_get_area(key) if key else None
        return labels(area, key)

    def effective_area(record):
        device = devices.async_get(record.device_id) if record and record.device_id else None
        return (record.area_id if record else None) or (
            device_registry.async_get_effective_area_id(hass, device) if device else None)

    def selected_rooms(labels):
        labels = {normalize_title(name) for name in labels}
        return {area.id for area in areas.async_list_areas()
                if labels.intersection(map(normalize_title, area_names(area.id)))}

    def strings(value):
        return (value,) if isinstance(value, str) else (
            tuple(item for item in value if isinstance(item, str)) if isinstance(value, (tuple, list)) else ())

    device = devices.async_get(context.device_id) if context.device_id else None
    origin = area_names(device_registry.async_get_effective_area_id(hass, device)) if device else ()
    floor_labels = {floor.floor_id: labels(floor, floor.floor_id) for floor in floors.async_list_floors()}
    area_labels = {area.id: area_names(area.id) for area in areas.async_list_areas()}
    floor_rooms = {floor: {area.id for area in areas.async_list_areas() if area.floor_id == floor}
                   for floor in floor_labels}
    scoped_areas = selected_rooms(strings(args.get("area")))
    if "floor" in args:
        selected_floors = [set(key for key, names in floor_labels.items()
                               if normalize_title(value) in map(normalize_title, names))
                           for value in strings(args["floor"])]
        floor_scope = set().union(*(floor_rooms[next(iter(ids))] for ids in selected_floors)) if (
            selected_floors and all(len(ids) == 1 for ids in selected_floors)) else set()
        scoped_areas = scoped_areas & floor_scope if "area" in args else floor_scope
    if "area" in args and any(len(selected_rooms((value,))) != 1 for value in strings(args["area"])):
        scoped_areas = set()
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
                    if state := hass.states.get(value):
                        names.update(intent.async_get_entity_aliases(hass, record, state=state))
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
                    names.update(area_names(effective_area(record)))
            elif key == "device_id":
                record = devices.async_get(value)
                if record:
                    names.update(filter(None, (record.name_by_user, record.name)))
                    names.update(area_names(device_registry.async_get_effective_area_id(hass, record)))
            alias_index[(key, value)] = names
    if not light:
        return origin, alias_index, None, False

    language = normalize_title(text)
    # Match the entire registered room first when it contains a floor name.
    # A stand-alone floor name expands only through actual registry membership.
    known = {(False, area): names for area, names in area_labels.items()}
    known.update({(True, floor): names for floor, names in floor_labels.items()})
    named_rooms, ambiguous = _registered_light_rooms(known, floor_rooms, language)
    rooms = named_rooms or set(pending_rooms) or selected_rooms(origin)
    from homeassistant.components.homeassistant import async_should_expose
    from homeassistant.auth.permissions.const import POLICY_CONTROL

    user_id = getattr(context.context, "user_id", None)
    user = await hass.auth.async_get_user(user_id) if user_id else None
    candidates = {}
    for state in hass.states.async_all("light"):
        record = entities.async_get(state.entity_id)
        area = effective_area(record)
        if (area and async_should_expose(hass, context.assistant, state.entity_id)
                and (not user_id or user and user.permissions.check_entity(state.entity_id, POLICY_CONTROL))):
            names = tuple(name for name in (*getattr(record, "aliases", ()), state.name,
                                             *intent.async_get_entity_aliases(hass, record, state=state))
                          if isinstance(name, str) and name)
            candidates[state.entity_id] = (area, names)
    if "floor" in args and "area" not in args:
        scoped_areas.intersection_update(area for area, _ in candidates.values())
    return origin, alias_index, (rooms, scoped_areas, candidates), ambiguous


def _light_intent(text, rooms, available, whole=False):
    """Resolve each named room independently and keep singular targets narrow."""
    language = _EXCEPT.split(normalize_title(text), maxsplit=1)[0]
    named_lights = {}
    for eid, (area, names) in available.items():
        if not rooms or area in rooms:
            for name in (eid, *names):
                if named_target(name, language):
                    named_lights.setdefault(normalize_title(name), set()).add(eid)
    explicit = {next(iter(ids)) for ids in named_lights.values() if len(ids) == 1}
    named_areas = {available[eid][0] for eid in explicit}
    by_room = {room: {eid for eid, (area, _) in available.items() if area == room} for room in rooms - named_areas}
    intended = explicit | set().union(*(by_room.values()))
    allow_all = whole or bool(_ALL.search(language) or _PLURAL_LIGHT.search(language) or _LIGHTING.search(language))
    both = bool(_BOTH.search(language))
    if both and not allow_all and (len(intended) != 2 or (len(rooms) != 1 and explicit != intended)):
        return intended, intended
    choices = set().union(*(ids for ids in by_room.values() if len(ids) > 1)) if not (allow_all or both) else set()
    return intended, choices


def _light_question(args, text, scope, previous, whole=False, *, offered=()):
    """A room confirms a scope. A singular request still needs one light."""
    rooms, scoped, available = scope
    language = normalize_title(text)
    if offered:
        # Keep the actual offered set, including when fresh entities appear.
        # If any offered entity is no longer controllable, reconfirm the scope.
        if not set(offered).issubset({eid for eid, (area, _) in available.items() if area in rooms}):
            return "A lámpák köre megváltozott. Melyiket kapcsoljam?", set()
        intended, choices = set(offered), set()
    else:
        intended, choices = _light_intent(text, rooms, available, whole)
    targets = target_values(args)
    named = {value for key, value in targets if key == "name"}
    entities = {value for key, value in targets if key == "entity_id"}
    selection = {eid for eid, (area, names) in available.items()
                 if (not {"area", "floor"}.intersection(args) or area in scoped)
                 and (not named or named.intersection(map(normalize_title, names)))
                 and (not entities or normalize_title(eid) in entities)}
    selected_names = {normalize_title(name) for eid in selection for name in available[eid][1]}
    selected_areas = {available[eid][0] for eid in selection}
    if (not targets or (named - selected_names) or (entities - set(map(normalize_title, selection)))
            or ({"area", "floor"}.intersection(args) and (not scoped or scoped - selected_areas))
            or set(args) & {"device_id", "label_id"}):
        selection.clear()
    if not offered and _REFER_BACK.search(language):
        prior = {value for key, value in previous if key == "entity_id"}
        if selection and {normalize_title(eid) for eid in selection}.issubset(prior):
            return None, selection
        if previous:
            return "Melyik korábban vezérelt lámpákra gondolsz?", set()
    if not intended:
        return None, set()
    if choices:
        return "Melyik lámpára gondolsz?" if len(rooms) != 1 else "Melyik lámpára gondolsz ebben a helyiségben?", set()
    if selection and selection.issubset(intended):
        return None, selection
    return "Melyik lámpára gondolsz ebben a helyiségben?" if rooms else "Melyik lámpára gondolsz?", set()


class VerifiedTarget:
    def __init__(self, tool, text, turn, previous=(), pending_light=None):
        self.tool = tool
        self.text = text
        self.turn = turn
        self.previous = frozenset(previous)
        self.pending_light = pending_light
        self.description = (
            f"{tool.description} Act or read a scoped device only with an explicit target or its real "
            "device-area context. If missing, ask one short question, retain the original task and "
            "wait for the reply. A device search or a previous unrelated area does not select a target. "
            "A room reply supplies the room for the pending action. If multiple lights match a singular "
            "request, ask which light in that room and name the available choices. "
            "Interpret scope and negation from the full utterance. Both lights requires exactly two "
            "identified lights. A reason given after a command is not a second operation. "
            "If the answer is 'mindet' (all), use the same room and pending action for all the offered lights. "
            "For an explicit whole-floor request use the registered floor selector if available. "
            "With an exception, call only for the included areas or devices. "
            "For distinct targets, call this tool for each target group until none is listed in remaining_targets. "
            "Report success only for confirmed targets. Without a pending choice, 'all of them' refers only to the last verified targets."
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
        language = normalize_title(self.text)
        domains = args.get("domain") or ()
        light = kind in _SWITCH and (
            _LAMP.search(language) or self.pending_light and kind == self.pending_light[0]
            or kind == "HassLightSet" or "light" in domains
            or any((key == "entity_id" and value.startswith("light."))
                   or (key == "name" and _LAMP.search(value)) for key, value in target_values(scoped))
            or _REFER_BACK.search(language) and any(value.startswith("light.") for _, value in self.previous))
        pending = self.pending_light if self.pending_light and kind == self.pending_light[0] else None
        whole = bool(pending and len(pending) > 2 and pending[2] and not _LAMP.search(language))
        offered = pending[3] if pending and len(pending) > 3 and _ALL_OFFERED.fullmatch(language) else ()
        origin, aliases, scope, ambiguous = await _context(
            hass, context, scoped, self.text, light=light, pending_rooms=pending[1] if pending else ())
        question, selected = (_light_question(scoped, self.text, scope, self.previous, whole, offered=offered)
                              if scope else (None, set()))
        if ambiguous:
            question = "Melyik helyiségre gondolsz?"
        if selected and _intent(self.tool) == "call_action" and (
                not args.get("action", "").startswith("light.")
                or set(scoped) not in ({"area"}, {"entity_id"})):
            question = "Melyik lámpára gondolsz?"
        if not question and not selected:
            if light:
                question = "Hol kapcsoljam fel?" if kind == "HassTurnOn" else "Melyik eszközre vagy helyiségre gondolsz?"
            else:
                question = target_question(self.tool, args, self.text, origin=origin, aliases=aliases,
                                           temperature=temperature, previous=self.previous)
        if question:
            if self.turn is not None:
                self.turn["target_clarification"] = question
                if scope:
                    _, choices = _light_intent(self.text, scope[0], scope[2], whole)
                    presenting = len(scope[0]) == 1 and choices and not ambiguous
                    # An unresolved exception is not a request to operate on
                    # the room supplied in a later reply.
                    if _EXCEPT.search(language) or (ambiguous and _NEGATED.search(language)):
                        self.turn.pop("pending_light_target", None)
                    else:
                        self.turn["pending_light_target"] = (
                            kind, frozenset() if ambiguous else frozenset(scope[0]),
                            whole or bool(_ALL.search(language)), frozenset(choices) if presenting else frozenset())
                    if presenting:
                        names = [scope[2][eid][1][0] for eid in sorted(choices)]
                        question = "Melyik lámpára gondolsz? " + " vagy ".join(names) + "?"
                        self.turn["target_clarification"] = question
            return ToolResult(data={"status": "clarification_required", "message": question}, error=True)
        if selected and _intent(self.tool) in {"HassTurnOn", "HassTurnOff", "HassToggle"}:
            tool_input = replace(tool_input, tool_args={**args, "domain": "light"})
        result = await self.tool.async_call(hass, tool_input, context)
        data = getattr(result, "data", None)
        if (kind in _SWITCH and self.turn is not None and not getattr(result, "error", True)
                and isinstance(data, dict) and (data.get("success") is True
                                                or data.get("response_type") == "action_done")):
            verified = self.turn.setdefault("verified_device_targets", set())
            self.turn.pop("target_clarification", None)
            self.turn.pop("pending_light_target", None)
            verified.update(value for value in target_values(scoped) if value[0] == "entity_id")
            for entry in (data.get("data") or {}).get("success", ()):
                if isinstance(entry, dict) and entry.get("type") == "entity" and isinstance(entry.get("id"), str):
                    verified.add(("entity_id", normalize_title(entry["id"])))
            if selected and scope:
                intended, _ = _light_intent(self.text, scope[0], scope[2], whole)
                missing = (set(offered) if offered else intended) - {value for key, value in verified if key == "entity_id"}
                self.turn["unverified_light_targets"] = missing
                if missing:
                    data["remaining_targets"] = sorted(missing)
        return result
