"""Isolated Spotify/Assist capabilities; reuse existing exposed tools only."""
from contextlib import contextmanager
import re

LIBRARY = "script__spotify_library"
ARTIST = "script__spotify_artist_playback"
SEARCH = "media_player__search_media"
PLAY = "media_player__play_media"
LIVE = {"GetLiveContext", "homeassistant__GetLiveContext"}
CONTROLS = {
    "pause": "HassMediaPause", "resume": "HassMediaUnpause",
    "next": "HassMediaNext", "previous": "HassMediaPrevious",
    "volume": "HassSetVolume", "volume_relative": "HassSetVolumeRelative",
    "mute": "HassMediaPlayerMute", "unmute": "HassMediaPlayerUnmute",
}
MODES = {
    "read": {"library", "state"}, "play": {"artist", "track", "album", "playlist"},
    "control": set(CONTROLS),
}
_URI = re.compile(r"spotify:(track|album|playlist):[A-Za-z0-9]{22}")


def control_name(name):
    for prefix in ("media_player__", "intent__"):
        if name.startswith(prefix):
            return name[len(prefix):]
    return name


def allowed(name, action, mode):
    if not isinstance(name, str) or not isinstance(mode, str) or mode not in MODES.get(action, ()):
        return False
    if mode == "library":
        return name == LIBRARY
    if mode == "artist":
        return name == ARTIST
    if mode == "playlist":
        return name in {LIBRARY, PLAY}
    if mode in ("track", "album"):
        return name in {SEARCH, PLAY}
    if mode == "state":
        return name in LIVE or name in {"HassGetState", "intent__HassGetState"}
    return name in LIVE or control_name(name) == CONTROLS[mode]


def _data(result):
    if isinstance(result, dict):
        return result if not result.get("error") else None
    data = getattr(result, "data", None)
    if getattr(result, "error", True) or not isinstance(data, dict) or data.get("error"):
        return None
    return data


def _library(data):
    value = data.get("result") if isinstance(data, dict) else None
    if not isinstance(value, dict) or type(value.get("count")) is not int or value["count"] < 0:
        return None
    rows = value.get("playlists")
    if not isinstance(rows, list) or len(rows) != value["count"] or len(rows) > 100:
        return None
    if any(not isinstance(row, dict) or not isinstance(row.get("name"), str)
           or not isinstance(row.get("uri"), str) or not _URI.fullmatch(row["uri"])
           or not row["uri"].startswith("spotify:playlist:") for row in rows):
        return None
    return rows


def _target(args):
    values = tuple(args.get(k) or "" for k in ("player_name", "player_area", "player_floor"))
    if not isinstance(values[0], str) or not values[0].strip() or any(not isinstance(v, str) for v in values):
        return None
    return values


def _wrap(tool, action, mode, state):
    from homeassistant.helpers.llm import Tool, ToolResult

    def reject(message):
        return ToolResult(error=True, data={"error": message})

    class MusicTool(Tool):
        def __init__(self):
            for key in ("name", "title", "description", "parameters", "annotations", "integration"):
                setattr(self, key, getattr(tool, key, None))

        async def async_call(self, hass, tool_input, llm_context):
            args = tool_input.tool_args
            name = tool.name
            write = name in {ARTIST, PLAY} or action == "control" and control_name(name) == CONTROLS[mode]
            if write and state["attempted"]:
                return reject("A lejátszási művelet nem ismételhető automatikusan.")
            if name == ARTIST:
                artist = args.get("artist")
                if not isinstance(artist, str) or not artist.strip() or len(artist) > 200:
                    return reject("Az előadó neve szükséges.")
            if name in {SEARCH, PLAY} and _target(args) is None:
                return reject("A lejátszó pontos neve szükséges.")
            if name == SEARCH:
                if state["reads"] >= 3:
                    return reject("A keresési limit elérve.")
                # Nested search is permitted only from an already returned item
                # on the same player; never use a model-invented source URI.
                within = args.get("within_media_content_id")
                within_type = args.get("within_media_content_type")
                if (within is not None or within_type is not None) and (
                        not isinstance(within, str) or not isinstance(within_type, str)
                        or (within, within_type, _target(args)) not in state["searchable"]):
                    return reject("A keresés forrása nem igazolt.")
                state["reads"] += 1
            if name == LIBRARY:
                if state["reads"] >= 1:
                    return reject("A saját lejátszási listákat már lekérdeztem.")
                state["reads"] += 1
            if name == PLAY:
                uri = args.get("media_content_id")
                kind = args.get("media_content_type")
                if not isinstance(uri, str) or not _URI.fullmatch(uri) or not uri.startswith("spotify:"+mode+":"):
                    return reject("A Spotify médiaazonosító nem igazolt.")
                if mode == "playlist":
                    if kind != "playlist" or uri not in state["playlists"]:
                        return reject("A saját lejátszási lista nem szerepel az aktuális találatokban.")
                elif not isinstance(kind, str) or (uri, kind, _target(args)) not in state["playable"]:
                    return reject("A médiaazonosító nem az aktuális lejátszó kereséséből származik.")
            if action == "control" and write:
                # The native media control matcher otherwise may target all
                # playing devices. The configured default comes from Assist.
                if not isinstance(args.get("name"), str) or not args["name"].strip():
                    return reject("A vezérelni kívánt lejátszó neve szükséges.")
            if write:
                state["attempted"] = True
            response = await tool.async_call(hass, tool_input, llm_context)
            data = _data(response)
            if name == LIBRARY and data is not None:
                rows = _library(data)
                if rows is None:
                    return reject("A Spotify Library válasza nem ellenőrizhető.")
                state["playlists"].update(row["uri"] for row in rows)
            if name == SEARCH and isinstance(data, dict):
                rows = data.get("results")
                if isinstance(rows, list):
                    for row in rows[:35]:
                        if not isinstance(row, dict):
                            continue
                        uri, kind = row.get("media_content_id"), row.get("media_content_type")
                        if not isinstance(uri, str) or not isinstance(kind, str):
                            continue
                        entry = (uri, kind, _target(args))
                        if row.get("can_play") is True:
                            state["playable"].add(entry)
                        if row.get("can_search") is True:
                            state["searchable"].add(entry)
            return response

    return MusicTool()


@contextmanager
def semantic_music_scope(chat, action, mode):
    if chat is None or not isinstance(mode, str) or mode not in MODES.get(action, ()):
        raise RuntimeError("Music scope unavailable")
    original = chat.async_provide_llm_data
    own = chat.__dict__.get("async_provide_llm_data")
    old_extra = getattr(chat, "extra_system_prompt", None)
    old_system = chat.content[0] if getattr(chat, "content", None) else None
    chat.llm_api = None
    state = {"attempted": False, "reads": 0, "playlists": set(), "playable": set(), "searchable": set()}

    async def provide(*args, **kwargs):
        chat.llm_api = None
        await original(*args, **kwargs)
        api = chat.llm_api
        if api is None:
            raise RuntimeError("Music tools unavailable")
        selected = [tool for tool in api.tools if allowed(tool.name, action, mode)]
        names = {tool.name for tool in selected}
        required = {"library": {LIBRARY}, "artist": {ARTIST}, "playlist": {LIBRARY, PLAY},
                    "track": {SEARCH, PLAY}, "album": {SEARCH, PLAY}}.get(mode, set())
        if (not selected or len(names) != len(selected) or not required <= names
                or action == "control" and sum(control_name(n) == CONTROLS[mode] for n in names) != 1):
            chat.llm_api = None
            raise RuntimeError("Required music capability unavailable")
        api.tools = [_wrap(tool, action, mode, state) for tool in selected]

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


def semantic_music_result(contents, action, mode):
    results = [item for item in contents if getattr(item, "role", None) == "tool_result"]
    if not results or any(not allowed(getattr(item, "tool_name", None), action, mode) for item in results):
        return False
    if mode == "library":
        return len(results) == 1 and _library(_data(results[0].result)) is not None
    if mode == "state":
        return any(isinstance(data := _data(item.result), dict) and
                   (isinstance(data.get("result"), str) and data["result"].strip()
                    or data.get("response_type") == "query_answer" and isinstance(data.get("data"), dict)
                    and not data["data"].get("failed")) for item in results)
    writes = [item for item in results if item.tool_name in {ARTIST, PLAY}
              or action == "control" and control_name(item.tool_name) == CONTROLS[mode]]
    if len(writes) != 1:
        return False
    data = _data(writes[0].result)
    if not isinstance(data, dict):
        return False
    if mode == "artist":
        return isinstance(data.get("result"), dict) and data["result"].get("success") is True
    if action == "play":
        before = results[:results.index(writes[0])]
        if mode == "playlist":
            evidence = any(item.tool_name == LIBRARY and bool(_library(_data(item.result))) for item in before)
        else:
            evidence = any(item.tool_name == SEARCH and isinstance(search := _data(item.result), dict)
                           and isinstance(search.get("results"), list)
                           and any(isinstance(row, dict) and row.get("can_play") is True
                                   and isinstance(row.get("media_content_id"), str)
                                   and row["media_content_id"].startswith("spotify:"+mode+":")
                                   and _URI.fullmatch(row["media_content_id"]) for row in search["results"])
                           for item in before)
        return bool(evidence) and data.get("success") is True
    details = data.get("data")
    return (data.get("response_type") == "action_done" and isinstance(details, dict)
            and not details.get("failed") and isinstance(details.get("success"), list)
            and bool(details["success"]))
