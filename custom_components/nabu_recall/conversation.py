"""Transparent wrapper retaining the actual assistant speech and device control."""
import logging
from dataclasses import replace as _replace_content, is_dataclass
from contextlib import contextmanager, nullcontext as _passthrough
from homeassistant.components import conversation
from homeassistant.components.conversation import ConversationEntity
from homeassistant.components.conversation.const import ConversationEntityFeature
from homeassistant.const import MATCH_ALL
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from .gateway import Bridge
from .request_trace import RequestTrace
from .memory_tool import MemoryRead, assist_upstream, native_only
from .repo_instructions import compose_instructions
from .calendar_mutation import calendar_user_text, calendar_turn, discard_series_delete_confirmation
from .calendar_engine import resolve_series_reply
from .calendar_draft import bind_draft
from .calendar_guard import calendar_tool_scope, unverified_calendar_read
import re
from time import monotonic

_LOGGER = logging.getLogger(__name__)

@contextmanager
def suppress_nested_text():
    """Suppress only nested assistant text; retain tool diagnostics and restore listener."""
    try:
        from homeassistant.components.conversation.chat_log import current_chat_log
    except ImportError:
        yield
        return
    chat_log = current_chat_log.get()
    listener = getattr(chat_log, "delta_listener", None)
    if listener is None:
        yield
        return

    def filtered(log, delta):
        if delta.get("role") == "tool_result" or delta.get("tool_calls"):
            listener(log, {k: v for k, v in delta.items() if k != "content"})
    chat_log.delta_listener = filtered
    try:
        yield
    finally:
        chat_log.delta_listener = listener


def record_direct_reply(agent_id, answer):
    """Preserve direct replies in the active HA log without replaying tools."""
    try:
        from homeassistant.components.conversation.chat_log import (
            AssistantContent, current_chat_log,
        )
        chat = current_chat_log.get()
    except (ImportError, LookupError):
        return
    if chat is None:
        return
    # HA publishes the entire AssistantContent to subscribers. Record only
    # the actual spoken acknowledgement, never the bridge's internal effects.
    chat.async_add_assistant_content_without_tools(
        AssistantContent(agent_id=agent_id, content=answer))


def remember_invalidated_facts(chat, outcome):
    """Keep only verified old values in this conversation's private state."""
    if chat is None or outcome.get("status") != "confirmed":
        return
    effects = outcome.get("effects")
    if not isinstance(effects, list):
        return
    old = list(getattr(chat, "_nabu_invalidated_facts", ()))
    for effect in effects:
        if not isinstance(effect, dict) or effect.get("action") not in ("update", "delete"):
            continue
        before = effect.get("before")
        after = effect.get("after")
        if isinstance(before, str) and before.strip() and before != after:
            value = before.strip().rstrip(".!?").casefold()
            if value and value not in old:
                old.append(value)
        if isinstance(after, str):
            value = after.strip().rstrip(".!?").casefold()
            old = [x for x in old if x != value]
    chat._nabu_invalidated_facts = tuple(old[-32:])


def history_candidates(chat):
    """Bounded plain-text history; do not send tools, attachments or current input."""
    if chat is None:
        return []
    last_user = max((i for i, item in enumerate(chat.content)
                     if getattr(item, "role", None) == "user"), default=len(chat.content))
    result = []
    for i in range(max(0, last_user - 12), last_user):
        item = chat.content[i]
        role = getattr(item, "role", None)
        text = getattr(item, "content", None)
        if role not in ("user", "assistant") or not isinstance(text, str) or not 0 < len(text) <= 500:
            continue
        if any(getattr(item, key, None) for key in ("tool_calls", "native", "attachments", "thinking_content")):
            continue
        result.append({"id": i, "role": role, "text": text})
    return result


@contextmanager
def scoped_memory_history(chat, memory, selected_ids=(), candidates=()):
    """Temporarily mask exact obsolete text for current authoritative reads.

    Keep indices, tool calls/results, current input and original log intact.
    Do not guess paraphrases or remove a whole conversational turn.
    """
    if chat is None or not isinstance(memory, str) or not memory:
        yield
        return
    current_only = memory.startswith(("CURRENT OWNERSHIP LOOKUP.",
                                      "CURRENT CONFIRMED DURABLE FACTS ONLY."))
    # General mixed/history requests are not safe to mask without an
    # authoritative current-only retrieval signal.
    if not current_only and not selected_ids:
        yield
        return
    originals = []
    durable_values = [line[6:].strip().rstrip(".!?").casefold() for line in memory.splitlines() if line.startswith("Fact: ")]
    invalid = tuple(value for value in getattr(chat, "_nabu_invalidated_facts", ())
                    if not any(value in fact for fact in durable_values))
    allowed = {item["id"]: item["text"] for item in candidates if item["role"] == "assistant"}
    selected = {i for i in selected_ids if type(i) is int} if isinstance(selected_ids, list) else set()
    # Previously answered history queries cannot establish present ownership.
    # Identity rather than index survives appended turns; keep only bounded
    # references to actual assistant content in this ChatLog.
    historical = getattr(chat, "_nabu_historical_answers", ()) if current_only else ()
    try:
        # Keep the latest user utterance. HA adds it before agent dispatch.
        last_user = max((i for i, item in enumerate(chat.content)
                         if getattr(item, "role", None) == "user"), default=len(chat.content))
        for i, item in enumerate(chat.content[:last_user]):
            role = getattr(item, "role", None)
            text = getattr(item, "content", None)
            if role not in ("user", "assistant") or not isinstance(text, str):
                continue
            if (getattr(item, "tool_calls", None) or getattr(item, "native", None)
                    or getattr(item, "attachments", None) or getattr(item, "thinking_content", None)):
                continue
            semantic_mask = role == "assistant" and ((i in selected and allowed.get(i) == text) or any(item is old for old in historical))
            if not semantic_mask and (not current_only or not any(value in text.casefold() for value in invalid)):
                continue
            # Only exact obsolete statements are masked, not all prior messages.
            # An empty authoritative retrieval alone does not identify a target.
            masked = "[Historical assistant statement omitted for current-memory lookup.]" if semantic_mask else text
            if not semantic_mask:
                for value in invalid:
                    masked = re.sub(re.escape(value), "[historical value omitted]", masked, flags=re.I)
            if masked != text and is_dataclass(item):
                replacement = _replace_content(item, content=masked)
                originals.append((i, item, replacement))
                chat.content[i] = replacement
        yield
    finally:
        for i, original, replacement in originals:
            if i < len(chat.content) and chat.content[i] is replacement:
                chat.content[i] = original


def extract_spoken_answer(result):
    """Read Home Assistant IntentResponse speech in dict or attribute form."""
    response = getattr(result, "response", None)
    speech = getattr(response, "speech", None)
    if isinstance(speech, dict):
        plain = speech.get("plain")
    else:
        plain = getattr(speech, "plain", None)
    if isinstance(plain, dict):
        answer = plain.get("speech")
    else:
        answer = getattr(plain, "speech", None)
    return answer if isinstance(answer, str) else ""


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([RecallAgent(entry)])

class RecallAgent(ConversationEntity):
    _attr_name = "Nabu Recall – memória"
    _attr_should_poll = False
    _attr_supported_features = ConversationEntityFeature.CONTROL
    _attr_supports_streaming = False

    def __init__(self, entry):
        self.entry = entry
        self._attr_unique_id = f"{entry.entry_id}_recall"

    @property
    def supported_languages(self):
        return MATCH_ALL

    async def async_added_to_hass(self):
        await super().async_added_to_hass()
        conversation.async_set_agent(self.hass, self.entry, self)

    async def async_will_remove_from_hass(self):
        conversation.async_unset_agent(self.hass, self.entry)
        await super().async_will_remove_from_hass()

    async def async_process(self, user_input):
        token = calendar_user_text.set(user_input.text)
        try:
            from homeassistant.components.conversation.chat_log import current_chat_log
            chat = current_chat_log.get()
        except (ImportError, LookupError):
            chat = None
        state = {'conversation_id': getattr(chat, 'conversation_id', None) or user_input.conversation_id,
                 'entry_id': getattr(self.entry, 'entry_id', None),
                 'user_id': getattr(user_input.context, 'user_id', None),
                 'device_id': user_input.device_id, 'request_trace': RequestTrace()}
        turn_token = calendar_turn.set(state)
        try:
            result = await self._process_turn(user_input)
            if "unbound_calendar_draft" in state or "unbound_calendar_evidence" in state:
                bind_draft(self.hass, state, result.conversation_id)
            if state.get("calendar_draft_pending"):
                result.continue_conversation = True
            prompt = state.get("series_confirmation_prompt")
            if prompt:
                if extract_spoken_answer(result) == prompt:
                    result.continue_conversation = True
                else:
                    discard_series_delete_confirmation(self.hass)
            else:
                # A pending confirmation can only apply to the very next turn.
                discard_series_delete_confirmation(self.hass)
            return result
        except BaseException:
            discard_series_delete_confirmation(self.hass)
            raise
        finally:
            calendar_turn.reset(turn_token)
            calendar_user_text.reset(token)

    async def _process_turn(self, user_input):
        opts = self.entry.data
        upstream = opts["upstream"]
        if upstream in (self.entity_id, user_input.agent_id):
            raise ValueError("Nabu Recall cannot call itself as upstream agent")
        bridge = Bridge(async_get_clientsession(self.hass), opts["url"], opts["token"])
        trace = calendar_turn.get()["request_trace"]
        bridge.trace = trace
        # Nabu Recall behavioral instructions are shipped with this integration
        # and are never copied into the user's editable OpenAI Instructions field.
        # The upstream HA OpenAI agent still controls HA tools and chat behavior.
        if not assist_upstream(self.hass, upstream):
            from homeassistant.helpers import intent
            response = intent.IntentResponse(language=user_input.language)
            answer = "A Recall használatához kizárólag Assist-vezérlésre beállított OpenAI ügynök szükséges."
            response.async_set_speech(answer)
            record_direct_reply(self.entity_id, answer)
            trace.outcome = "upstream_unavailable"
            await self._log(bridge, user_input.text, answer, user_input.conversation_id or "",
                            native_only=True)
            return conversation.ConversationResult(response=response,
                                                   conversation_id=user_input.conversation_id or "")
        try:
            from homeassistant.components.conversation.chat_log import current_chat_log
            chat = current_chat_log.get()
        except (ImportError, LookupError):
            chat = None
        candidates = history_candidates(chat)
        extra = compose_instructions(user_input.extra_system_prompt, None)

        async def edit(args):
            outcome = await bridge.manage(user_input.text, calendar_turn.get()["conversation_id"] or "", intent=args)
            if chat is not None:
                remember_invalidated_facts(chat, outcome)
            return outcome

        async def resolve(args):
            outcome = await resolve_series_reply(self.hass, self.entry, user_input.context, args["decision"])
            calendar_turn.get()["series_reply_message"] = outcome["message"]
            return outcome

        def mask(value):
            return scoped_memory_history(chat, value, getattr(bridge, "obsolete_history_ids", []), candidates)
        read = MemoryRead(self.entry, bridge, user_input.text, candidates, mask)
        read.actions = {"nabu_recall__memory_manage": edit, "nabu_recall__series_reply": resolve}
        start = len(chat.content) if chat is not None else 0
        previous_time, previous_targets = getattr(chat, "_nabu_verified_device_targets", (0, ()))
        if monotonic() - previous_time > 300:
            previous_targets = ()
        light_time, pending_light = getattr(chat, "_nabu_pending_light_target", (0, None))
        if monotonic() - light_time > 300:
            pending_light = None
        with read.scope(), calendar_tool_scope(chat, user_input.text, calendar_turn.get(),
                                              previous_targets, pending_light) as write_error:
            with suppress_nested_text() if chat is not None else _passthrough():
                upstream_started = monotonic()
                result = await conversation.async_converse(
                    self.hass, text=user_input.text,
                    conversation_id=user_input.conversation_id,
                    context=user_input.context, language=user_input.language,
                    agent_id=upstream, device_id=user_input.device_id,
                    satellite_id=user_input.satellite_id, extra_system_prompt=extra)
                trace.upstream_ms = round((monotonic() - upstream_started) * 1000, 1)
        memory = read.context or ""
        receipt_reply = None
        if chat is not None:
            chat._nabu_verified_device_targets = (monotonic(), calendar_turn.get().get("verified_device_targets", ()))
            chat._nabu_pending_light_target = (monotonic(), calendar_turn.get().get("pending_light_target"))
            from .calendar_guard import agenda_departure_reply, calendar_receipt_reply
            contents = chat.content[start:]
            receipt_reply = (agenda_departure_reply(contents, user_input.language)
                             or calendar_receipt_reply(contents, user_input.language))
        answer = receipt_reply or extract_spoken_answer(result)
        # Only validate an answer after the agent has chosen its tools.
        verified = None
        if read.outcome:
            if read.outcome.get("status") == "clarification_required":
                result.continue_conversation = True
            verified = read.outcome["message"]
            if read.outcome.get("additional_request") is True and verified not in answer:
                verified = (verified + " " + answer).strip()
        if verified:
            answer = verified
            result.response.async_set_speech(answer)
        # A series confirmation exists only after the backend has verified and
        # bound the exact parent. Publish that question ourselves, even without
        # a HA ChatLog or when the upstream model paraphrases it. Never infer a
        # pending operation from model-generated speech.
        prepared_prompt = calendar_turn.get().get("series_confirmation_prompt")
        series_message = calendar_turn.get().get("series_reply_message")
        write_result = calendar_turn.get().get("calendar_write_result")
        calendar_reply = None
        if write_result is not None:
            from .calendar_guard import unconfirmed_calendar_reply
            calendar_reply = unconfirmed_calendar_reply(write_result)
        if calendar_reply and chat is None:
            answer = calendar_reply
            result.response.async_set_speech(answer)
        if (prepared_prompt or series_message) and chat is None:
            answer = prepared_prompt or series_message
            result.response.async_set_speech(answer)
        if chat is not None:
            # Only explicit history-only questions; mixed requests and live
            # tool calls must not be classified as historical answers.
            if (memory.startswith("RETRIEVED HISTORICAL DATA.")
                    and re.fullmatch(r"\s*(?:miről beszélgettünk|mit beszéltünk|mit mondtam|mit mondtál)\s+(?:korábban|régebben|múltkor|tegnap)\b[^?!;,]*[?!. ]*", user_input.text, re.I)
                    and not re.search(r"\b(?:és|most|jelenleg|illetve)\b", user_input.text, re.I)):
                prior = list(getattr(chat, "_nabu_historical_answers", ()))
                prior.extend(item for item in chat.content[start:]
                             if getattr(item, "role", None) == "assistant"
                             and getattr(item, "content", None)
                             and not any(getattr(item, key, None) for key in ("tool_calls", "native", "thinking_content")))
                chat._nabu_historical_answers = tuple(prior[-12:])
            contents = chat.content[start:]
            correction = prepared_prompt or series_message or write_error(contents) or calendar_reply or verified or receipt_reply
            if correction is None:
                correction = unverified_calendar_read(contents)
            clarification = calendar_turn.get().get("target_clarification")
            if clarification:
                result.continue_conversation = True
                if not any(getattr(row, "role", None) == "tool_result"
                           and getattr(row, "tool_name", "").startswith("nabu_recall__") for row in contents):
                    correction = clarification
            if correction is None and calendar_turn.get().get("unverified_light_targets"):
                correction = "A kért lámpák egy részének kapcsolását nem tudtam igazolni."
            if correction is not None:
                answer = correction
                result.response.async_set_speech(answer)
                # Replace the last assistant text so subsequent turns cannot reuse it.
                from dataclasses import replace
                if contents and getattr(chat.content[-1], "role", None) == "assistant" and not getattr(chat.content[-1], "tool_calls", None):
                    if is_dataclass(chat.content[-1]):
                        chat.content[-1] = replace(chat.content[-1], content=answer)
                    else:
                        chat.content[-1].content = answer
                else:
                    record_direct_reply(self.entity_id, answer)
            listener = getattr(chat, "delta_listener", None)
            if listener is not None:
                listener(chat, {"role": "assistant", "content": answer})
        # Await only the authenticated SQLCipher append. The APP owns the
        # persisted learning queue and does not wait for inference on this path.
        live = (read.action is not None or
                (chat is not None and read.context is None and not read.failed and native_only(chat.content[start:])))
        if chat is not None:
            trace.read_tools(chat.content[start:])
        trace.record_targets(calendar_turn.get())
        if (calendar_turn.get().get("target_clarification") or prepared_prompt
                or calendar_turn.get().get("calendar_draft_pending") or getattr(result, "continue_conversation", False)):
            trace.outcome = "clarification_required"
        elif not answer:
            trace.outcome = "unverified"
        await self._log(bridge, user_input.text, answer,
                        result.conversation_id or user_input.conversation_id or "",
                        native_only=live, memory_action="rejected" if read.action and read.outcome and read.outcome.get("status") != "confirmed" else None)
        return result

    async def _log(self, bridge, user, assistant, conversation_id, *, native_only=False, memory_action=None):
        try:
            await bridge.log(user, assistant, conversation_id, native_only=native_only, memory_action=memory_action)
        except Exception:
            _LOGGER.warning("Nabu Recall transcript logging failed; assistant remained available")
