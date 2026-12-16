"""Turn-local native HA device capability isolation for the semantic pilot."""
from contextlib import contextmanager

HA_CONTROL_INTENTS = frozenset({
    "HassTurnOn", "HassTurnOff", "HassLightSet",
    "HassClimateSetTemperature", "HassSetPosition", "HassFanSetSpeed",
})
_READ_INTENTS = frozenset({"HassGetState", "HassClimateGetTemperature"})
_LIVE_CONTEXT = frozenset({"GetLiveContext", "homeassistant__GetLiveContext"})
_POWER_DOMAINS = frozenset({"light", "switch", "fan", "climate", "humidifier", "cover", "input_boolean"})


def semantic_ha_tool(name, action, native_intent=None):
    if not isinstance(name, str) or action not in ("read", "control"):
        return False
    if name in _LIVE_CONTEXT or name.removeprefix("intent__") in _READ_INTENTS:
        return True
    return (action == "control" and native_intent in HA_CONTROL_INTENTS
            and name.removeprefix("intent__") == native_intent)


def _control_wrapper(tool, native_intent, attempt):
    # Same interface as the native NamespacedTool: retain schema, annotations,
    # integration and LLMContext; never directly call a service.
    from homeassistant.helpers.llm import Tool, ToolResult

    class SingleControlTool(Tool):
        def __init__(self):
            self.name = tool.name
            self.title = getattr(tool, "title", None)
            self.description = tool.description
            self.parameters = tool.parameters
            self.annotations = tool.annotations
            self.integration = tool.integration

        async def async_call(self, hass, tool_input, llm_context):
            if attempt["used"]:
                return ToolResult(error=True, data={"error": "A vezérlés nem ismételhető automatikusan."})
            args = tool_input.tool_args
            if native_intent in ("HassTurnOn", "HassTurnOff"):
                # Power intents are polymorphic: never allow an unspecified
                # or unsupported domain to implicitly invoke a script or scene.
                domains = args.get("domain")
                if isinstance(domains, str):
                    domains = [domains]
                if (not isinstance(domains, (list, tuple)) or not domains
                        or any(not isinstance(d, str) or d not in _POWER_DOMAINS for d in domains)):
                    return ToolResult(error=True, data={"error": "A vezérléshez támogatott eszköztípus szükséges."})
            attempt["used"] = True
            return await tool.async_call(hass, tool_input, llm_context)

    return SingleControlTool()


@contextmanager
def semantic_ha_scope(chat, action, native_intent=None):
    if chat is None or action not in ("read", "control"):
        raise RuntimeError("HA scope unavailable")
    if (action == "control" and (type(native_intent) is not str or native_intent not in HA_CONTROL_INTENTS)
            or action == "read" and native_intent is not None):
        raise RuntimeError("Native action unavailable")
    original = chat.async_provide_llm_data
    own = chat.__dict__.get("async_provide_llm_data")
    old_extra = getattr(chat, "extra_system_prompt", None)
    old_system = chat.content[0] if getattr(chat, "content", None) else None
    chat.llm_api = None
    attempt = {"used": False}

    async def provide(*args, **kwargs):
        chat.llm_api = None
        await original(*args, **kwargs)
        api = chat.llm_api
        if api is None:
            raise RuntimeError("Assist API unavailable")
        selected = [tool for tool in api.tools if semantic_ha_tool(tool.name, action, native_intent)]
        if len({tool.name for tool in selected}) != len(selected):
            chat.llm_api = None
            raise RuntimeError("Duplicate native tools")
        if action == "control":
            controls = [tool for tool in selected if tool.name.removeprefix("intent__") == native_intent]
            if len(controls) != 1:
                chat.llm_api = None
                raise RuntimeError("Native control action unavailable")
            chosen = controls[0]
            selected = [_control_wrapper(tool, native_intent, attempt) if tool is chosen else tool
                        for tool in selected]
        elif not selected:
            chat.llm_api = None
            raise RuntimeError("Native read action unavailable")
        api.tools = selected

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


def semantic_ha_result(contents, action, native_intent=None):
    """Require fresh native evidence; reject partial or unverified control."""
    results = [item for item in contents if getattr(item, "role", None) == "tool_result"]
    if not results or any(not semantic_ha_tool(getattr(item, "tool_name", None), action, native_intent)
                          for item in results):
        return False
    if action == "control":
        results = [item for item in results if item.tool_name.removeprefix("intent__") == native_intent]
        if len(results) != 1:
            return False
    for item in results:
        result = getattr(item, "result", None)
        data = getattr(result, "data", None)
        if getattr(result, "error", True) or not isinstance(data, dict) or data.get("error"):
            continue
        if action == "read" and item.tool_name in _LIVE_CONTEXT:
            if isinstance(data.get("result"), str) and data["result"].strip():
                return True
            continue
        details = data.get("data")
        if not isinstance(details, dict) or details.get("failed"):
            continue
        expected = "action_done" if action == "control" else "query_answer"
        if data.get("response_type") == expected:
            if action == "read" or (isinstance(details.get("success"), list) and details["success"]):
                return True
    return False
