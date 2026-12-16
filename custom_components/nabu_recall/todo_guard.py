"""Turn-local native HA to-do capabilities. No direct service calls."""
from contextlib import contextmanager

READ = "todo__get_items"
WRITES = {"create": "HassListAddItem", "update": "HassListCompleteItem",
          "delete": "HassListRemoveItem"}
ACTIONS = frozenset({"read", *WRITES})


def intent_name(name):
    for prefix in ("todo__", "intent__"):
        if name.startswith(prefix):
            return name[len(prefix):]
    return name


def allowed(name, action):
    return (isinstance(name, str) and action in ACTIONS
            and (name == READ or action in WRITES and intent_name(name) == WRITES[action]))


def _data(result):
    if isinstance(result, dict):
        return result if not result.get("error") else None
    data = getattr(result, "data", None)
    if getattr(result, "error", True) or not isinstance(data, dict) or data.get("error"):
        return None
    return data


def _items(data):
    rows = data.get("items") if isinstance(data, dict) else None
    if not isinstance(rows, list) or len(rows) > 500:
        return None
    if any(not isinstance(row, dict) or not isinstance(row.get("summary"), str)
           or not isinstance(row.get("uid"), str) or not row["uid"]
           or row.get("status") not in ("needs_action", "completed") for row in rows):
        return None
    return rows


def _valid_text(value, limit=500):
    return isinstance(value, str) and bool(value.strip()) and len(value) <= limit


def _wrap(tool, action, state):
    from homeassistant.helpers.llm import Tool, ToolResult

    def reject(message):
        return ToolResult(error=True, data={"error": message})

    class TodoTool(Tool):
        def __init__(self):
            for key in ("name", "title", "description", "parameters", "annotations", "integration"):
                setattr(self, key, getattr(tool, key, None))

        async def async_call(self, hass, tool_input, llm_context):
            args = tool_input.tool_args
            if tool.name == READ:
                name = args.get("todo_list")
                status = args.get("status", "needs_action")
                if not _valid_text(name, 200) or status not in ("needs_action", "completed", "all"):
                    return reject("A lista neve és állapotszűrője szükséges.")
                if state["reads"] >= 3:
                    return reject("A listalekérdezési limit elérve.")
                state["reads"] += 1
                # A failed refresh must invalidate older evidence for this list.
                state["lists"].pop(name, None)
                response = await tool.async_call(hass, tool_input, llm_context)
                rows = _items(_data(response))
                if rows is None:
                    return reject("A lista tartalma nem ellenőrizhető.")
                state["lists"][name] = (status, rows)
                return response
            if state["attempted"]:
                return reject("A listaművelet nem ismételhető automatikusan.")
            name, item = args.get("name"), args.get("item")
            if not _valid_text(name, 200) or not _valid_text(item):
                return reject("A lista és egy konkrét tétel szükséges.")
            if action in ("update", "delete"):
                snapshot = state["lists"].get(name)
                if snapshot is None or snapshot[0] != "all":
                    return reject("Előbb kérdezd le ugyanennek a listának az összes tételét.")
                matches = [row for row in snapshot[1]
                           if item == row["uid"] or item.strip().casefold() == row["summary"].strip().casefold()]
                if len(matches) != 1 or (action == "update" and matches[0]["status"] != "needs_action"):
                    return reject("A listatétel nem azonosítható egyértelműen vagy már teljesített.")
                # Use the verified UID instead of a potentially ambiguous label.
                # Preserve native validation, user/device context and tool ID.
                from homeassistant.helpers.llm import ToolInput
                tool_input = ToolInput(tool_name=tool_input.tool_name,
                    tool_args={**args, "item": matches[0]["uid"]}, id=tool_input.id,
                    external=getattr(tool_input, "external", False))
            state["attempted"] = True
            return await tool.async_call(hass, tool_input, llm_context)

    return TodoTool()


@contextmanager
def semantic_todo_scope(chat, action):
    if chat is None or action not in ACTIONS:
        raise RuntimeError("To-do scope unavailable")
    original = chat.async_provide_llm_data
    own = chat.__dict__.get("async_provide_llm_data")
    old_extra = getattr(chat, "extra_system_prompt", None)
    old_system = chat.content[0] if getattr(chat, "content", None) else None
    chat.llm_api = None
    state = {"attempted": False, "reads": 0, "lists": {}}

    async def provide(*args, **kwargs):
        chat.llm_api = None
        await original(*args, **kwargs)
        api = chat.llm_api
        if api is None:
            raise RuntimeError("To-do API unavailable")
        selected = [tool for tool in api.tools if allowed(tool.name, action)]
        names = {tool.name for tool in selected}
        if (len(names) != len(selected) or READ not in names
                or action != "read" and sum(intent_name(n) == WRITES[action] for n in names) != 1):
            chat.llm_api = None
            raise RuntimeError("Required to-do tools unavailable")
        api.tools = [_wrap(tool, action, state) for tool in selected]

    chat.async_provide_llm_data = provide
    try:
        yield
    finally:
        chat.llm_api = None
        if hasattr(chat, "extra_system_prompt"):
            chat.extra_system_prompt = old_extra
        if old_system is not None and chat.content:
            chat.content[0] = old_system
        if own is None:
            del chat.async_provide_llm_data
        else:
            chat.async_provide_llm_data = own


def semantic_todo_result(contents, action):
    results = [item for item in contents if getattr(item, "role", None) == "tool_result"]
    if not results or any(not allowed(getattr(item, "tool_name", None), action) for item in results):
        return False
    if action == "read":
        return all(_items(_data(item.result)) is not None for item in results)
    writes = [item for item in results if intent_name(item.tool_name) == WRITES[action]]
    if len(writes) != 1:
        return False
    data = _data(writes[0].result)
    details = data.get("data") if isinstance(data, dict) else None
    if (not isinstance(details, dict) or data.get("response_type") != "action_done"
            or details.get("failed") or not isinstance(details.get("success"), list)
            or not details["success"]):
        return False
    if action in ("update", "delete"):
        before = results[:results.index(writes[0])]
        if not any(item.tool_name == READ and bool(_items(_data(item.result))) for item in before):
            return False
    return True
