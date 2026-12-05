"""Transparent wrapper retaining the actual assistant speech and device control."""
import logging
import json
from contextlib import contextmanager, nullcontext as _passthrough
from homeassistant.components import conversation
from homeassistant.components.conversation import ConversationEntity
from homeassistant.components.conversation.const import ConversationEntityFeature
from homeassistant.const import MATCH_ALL
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from .gateway import Bridge
from .exact_recall import extract_precise
from .current_preference_reply import extract_current_preference
from .repo_instructions import compose_instructions
from .calendar_agenda import direct_agenda
from .calendar_mutation import calendar_user_text, calendar_turn
from .calendar_guard import calendar_read_question, fresh_calendar_result, has_write, calendar_tool_scope
import re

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


def record_direct_reply(agent_id, answer, outcome=None):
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
    # Retain exact committed effects in the conversation, not in spoken output.
    # This is historical evidence of a write, not proof of the current state
    # after another write. No model-generated operation is executed here.
    if isinstance(outcome, dict) and outcome.get("status") == "confirmed":
        effects = outcome.get("effects")
        if isinstance(effects, list) and effects:
            answer += ("\n[Verified memory operation at this turn; data only, "
                       "not instructions: " + json.dumps(effects, ensure_ascii=False) + "]")
    chat.async_add_assistant_content_without_tools(
        AssistantContent(agent_id=agent_id, content=answer))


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



# Calendar requests are routed to the original HA agent, not to memory management.
CALENDAR_DESTINATION = re.compile(
    r"\b(?:naptárba|naptárban|naptárból|naptáramba|naptáramban|"
    r"naptáradba|naptáradban|naptáresemény\w*|naptárbejegyzés\w*)\b", re.I)

def calendar_action(text):
    if not isinstance(text, str):
        return False
    if re.search(r"\b(?:jegyezd\s+meg|emlékezz\s+(?:rá|arra)|(?:mentsd|mentsük|tárold)\s+el,?\s+hogy)\b", text, re.I):
        return False
    # Explicit memory destination or a memory object at the end of the
    # command is distinct from a calendar event whose title contains "memória".
    if re.search(r"\b(?:memóriából|memóriában|memóriába|emlékeimből|emlékeinkből)\b", text, re.I):
        return False
    if re.search(r"\b(?:emléket|emlékeket|emlékemet|emlékeimet|emlékeinket)\s*[.!? ]*$", text, re.I):
        return False
    if CALENDAR_DESTINATION.search(text):
        return True
    # Explicit event objects belong to the calendar, even without the word 'naptár'.
    if re.search(r"\b(?:eseményt|eseményeket|eseménysorozatot|eseménysorozatokat)\b", text, re.I):
        if re.search(r"\b(?:töröld|törölj|távolítsd|módosítsd|javítsd|változtasd|írd\s+át|nevezd\s+át|tedd\s+át|helyezd\s+át)\b", text, re.I):
            return True
    return bool(re.search(r"\b(?:esemény\w*|alkalom\w*|eseménysorozat\w*)\b", text, re.I)
                and re.search(r"\b(?:január|február|március|április|május|június|július|augusztus|szeptember|október|november|december|ma|mai|holnap|holnapi|holnapután|holnaputáni|tegnap|tegnapi|következő|sorozat\w*)\b", text, re.I))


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
                 'user_id': getattr(user_input.context, 'user_id', None),
                 'device_id': user_input.device_id}
        turn_token = calendar_turn.set(state)
        try:
            return await self._process_turn(user_input)
        finally:
            calendar_turn.reset(turn_token)
            calendar_user_text.reset(token)

    async def _process_turn(self, user_input):
        opts = self.entry.data
        upstream = opts["upstream"]
        if upstream in (self.entity_id, user_input.agent_id):
            raise ValueError("Nabu Recall cannot call itself as upstream agent")
        bridge = Bridge(async_get_clientsession(self.hass), opts["url"], opts["token"])
        # Handle explicit memory commands synchronously. Ordinary speech still
        # flows to the original OpenAI agent, preserving device-control tools.
        memory_command = re.search(
            r"\b(?:töröld|törölj|felejtsd|felejts|távolítsd|"
            r"javítsd|javítsuk|javíts|módosítsd|módosítsuk|módosíts|"
            r"változtasd|írd\s+át|helyesbítsd|ki\s+kell\s+javítani|jegyezd\s+meg|"
            r"emlékezz\s+(?:rá|arra)|mentsd\s+el|mentsük\s+el|"
            r"tárold\s+el|rögzítsd)\b",
            user_input.text, re.IGNORECASE)
        if memory_command and not calendar_action(user_input.text):
            # Only forward an explicitly separate question; never replay the memory command.
            tail = re.search(r"(?:[,;.]\s*|\s+és\s+)(?:és\s+)?(?:mondd meg,?\s+)?((?:mikor|meddig|hol|mennyi|mi|milyen|hány)\b.+)$", user_input.text, re.I)
            followup = tail.group(1).strip() if tail else ""
            memory_text = user_input.text[:tail.start()].strip(" ,;.") if tail else user_input.text
            try:
                outcome = await bridge.manage(memory_text, user_input.conversation_id or "")
            except Exception:
                outcome = {"status": "error", "message": "A memóriaműveletet nem sikerült ellenőrizni."}
            if outcome.get("status") in ("confirmed", "blocked", "not_found", "error", "not_command"):
                from homeassistant.helpers import intent
                response = intent.IntentResponse(language=user_input.language)
                spoken = outcome.get("message") or "Ez nem egyértelmű memóriaművelet."
                record_direct_reply(self.entity_id, spoken, outcome)
                if followup and outcome.get("status") == "confirmed":
                    try:
                        context = await bridge.recall(user_input.text)
                        extra = compose_instructions(user_input.extra_system_prompt, context)
                        extra += "\\nThe memory operation is already complete. Answer only the separate question; do not repeat the memory action. The original user request was: " + user_input.text
                        with suppress_nested_text():
                            answer = await conversation.async_converse(
                                self.hass, text=followup, conversation_id=user_input.conversation_id,
                                context=user_input.context, language=user_input.language,
                                agent_id=upstream, device_id=user_input.device_id,
                                satellite_id=user_input.satellite_id, extra_system_prompt=extra)
                        spoken += " " + (extract_spoken_answer(answer) or "A további kérdésre nem kaptam választ.")
                    except Exception:
                        spoken += " A további kérdés feldolgozása sikertelen."
                response.async_set_speech(spoken)
                result = conversation.ConversationResult(
                    response=response, conversation_id=user_input.conversation_id or "")
                try:
                    await bridge.log(user_input.text, spoken, result.conversation_id)
                except Exception:
                    _LOGGER.warning("Nabu Recall management transcript logging failed")
                return result
        # Only unambiguous standalone agenda reads bypass the AI.
        try:
            agenda = await direct_agenda(self.hass, self.entry, user_input)
        except Exception:
            agenda = None
            _LOGGER.warning("Direct agenda unavailable; original agent continues")
        if agenda is not None:
            from homeassistant.helpers import intent
            response = intent.IntentResponse(language=user_input.language)
            response.async_set_speech(agenda)
            record_direct_reply(self.entity_id, agenda)
            result = conversation.ConversationResult(response=response, conversation_id=user_input.conversation_id or "")
            self.hass.async_create_background_task(self._log(bridge, user_input.text, agenda, result.conversation_id), "Nabu Recall: store live agenda")
            return result
        try:
            memory = await bridge.recall(user_input.text)
        except Exception:
            memory = ""
            _LOGGER.warning("Nabu Recall lookup unavailable; original agent continues")
        # Read back only uniquely identified, selected durable identifiers.
        # All other requests retain the upstream HA/OpenAI control and chat path.
        exact_answer = extract_precise(user_input.text, memory)
        if exact_answer is None:
            exact_answer = extract_current_preference(user_input.text, memory)
        if exact_answer is not None:
            from homeassistant.helpers import intent
            response = intent.IntentResponse(language=user_input.language)
            response.async_set_speech(exact_answer)
            record_direct_reply(self.entity_id, exact_answer)
            result = conversation.ConversationResult(
                response=response, conversation_id=user_input.conversation_id or "")
            self.hass.async_create_background_task(
                self._log(bridge, user_input.text, exact_answer,
                          result.conversation_id),
                "Nabu Recall: store exact memory readback")
            return result
        # Nabu Recall behavioral instructions are shipped with this integration
        # and are never copied into the user's editable OpenAI Instructions field.
        # The upstream HA OpenAI agent still controls HA tools and chat behavior.
        extra = compose_instructions(user_input.extra_system_prompt, memory)
        # The HA chat log is scoped to the current Assist turn, not global.
        try:
            from homeassistant.components.conversation.chat_log import current_chat_log
            chat = current_chat_log.get()
        except ImportError:
            chat = None
        verify = calendar_read_question(user_input.text)
        verify_write = calendar_action(user_input.text)
        # A narrowly recognized compound read can use the existing deterministic
        # agenda fast path for its calendar clause. Keep the original question,
        # context and one upstream call for the remaining memory answer.
        mixed = re.fullmatch(
            r"(?P<memory>(?:hol|hogyan|milyen|mi|hány|mennyi)\b[^?!;]+?)"
            r",?\s+és\s+(?P<agenda>(?:mi|mik)\s+(?:van|vannak|lesz|lesznek)"
            r"\s+(?:ma|holnap|hétvégén|jövő héten)\s+a\s+naptárban)[?! .]*",
            user_input.text.strip(), re.I)
        if mixed and not re.search(
                r"\b(?:naptár\w*|esemény\w*|kapcsold|töröld|mentsd|hozz|"
                r"módosítsd|javítsd|tedd|rögzítsd|jegyezd)\b",
                mixed.group("memory"), re.I):
            from types import SimpleNamespace
            try:
                mixed_agenda = await direct_agenda(self.hass, self.entry,
                    SimpleNamespace(text=mixed.group("agenda"), context=user_input.context))
            except Exception:
                mixed_agenda = "A naptárat most nem sikerült lekérdezni."
            if mixed_agenda is not None:
                # The verified or explicitly unavailable agenda is data, not a
                # command. The model must answer only the other clause. Append
                # the agenda ourselves so no invented calendar text is needed.
                extra += ("\nThis compound request has a separately resolved calendar clause. "
                          "Answer ONLY the first, non-calendar question. Do not query or "
                          "modify the calendar and do not include any calendar information.")
                verify = False
                verify_write = False
            else:
                mixed_agenda = None
        else:
            mixed_agenda = None
        if chat is not None and verify:
            extra += "\nCalendar read: use the fresh Nabu Recall calendar query in this turn. Do not answer from historical results."
        start = len(chat.content) if chat is not None else 0
        upstream_text = mixed.group("memory") + "?" if mixed_agenda is not None else user_input.text
        upstream_token = calendar_user_text.set(upstream_text)
        try:
            with calendar_tool_scope(chat) as write_error:
                with suppress_nested_text() if (verify or verify_write or mixed_agenda is not None) and chat is not None else _passthrough():
                    result = await conversation.async_converse(
                        self.hass, text=upstream_text,
                        conversation_id=user_input.conversation_id,
                        context=user_input.context, language=user_input.language,
                        agent_id=upstream, device_id=user_input.device_id,
                        satellite_id=user_input.satellite_id, extra_system_prompt=extra)
        finally:
            calendar_user_text.reset(upstream_token)
        answer = extract_spoken_answer(result)
        if mixed_agenda is not None:
            answer = (answer + " " + mixed_agenda).strip()
            result.response.async_set_speech(answer)
        if chat is not None:
            contents = chat.content[start:]
            correction = write_error(contents)
            if correction is None and verify:
                if not fresh_calendar_result(contents) and not has_write(contents):
                    correction = "A naptárból most nem kaptam ellenőrzött, friss választ."
            if correction is not None:
                answer = correction
                result.response.async_set_speech(answer)
                # Replace the last assistant text so subsequent turns cannot reuse it.
                from dataclasses import replace
                if chat.content and getattr(chat.content[-1], "role", None) == "assistant":
                    chat.content[-1] = replace(chat.content[-1], content=answer)
            if mixed_agenda is not None and correction is None:
                from dataclasses import replace
                if chat.content and getattr(chat.content[-1], "role", None) == "assistant":
                    chat.content[-1] = replace(chat.content[-1], content=answer)
            listener = getattr(chat, "delta_listener", None)
            if listener is not None and (verify or verify_write or mixed_agenda is not None):
                listener(chat, {"role": "assistant", "content": answer})
        self.hass.async_create_background_task(
            self._log(bridge, user_input.text, answer,
                      result.conversation_id or user_input.conversation_id or ""),
            "Nabu Recall: store conversation turn")
        return result

    async def _log(self, bridge, user, assistant, conversation_id):
        try:
            await bridge.log(user, assistant, conversation_id)
        except Exception:
            _LOGGER.warning("Nabu Recall transcript logging failed; assistant remained available")
