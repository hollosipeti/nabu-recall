"""Spotify routing tests with existing script and media tool contracts."""
import ast
import importlib.util
import sys
import unittest
from contextlib import nullcontext
from dataclasses import dataclass, replace
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

ROOT=Path(__file__).resolve().parents[1]
HA=ROOT/"custom_components/nabu_recall"
spec=importlib.util.spec_from_file_location("semantic_music_guard",HA/"music_guard.py")
guard=importlib.util.module_from_spec(spec)
spec.loader.exec_module(guard)

class Tool:
    pass

@dataclass
class ToolResult:
    data: dict
    error: bool=False

TRACK="spotify:track:"+"a"*22
ALBUM="spotify:album:"+"b"*22
PLAYLIST="spotify:playlist:"+"c"*22
PLAYER={"player_name":"Test Spotify Player","player_area":"Test room"}
SEARCH_RESULT={"results":[{"media_content_id":TRACK,"media_content_type":"track","can_play":True},
                          {"media_content_id":ALBUM,"media_content_type":"album","can_play":True,"can_search":True}]}
LIBRARY_RESULT={"result":{"count":1,"playlists":[{"name":"Test playlist","uri":PLAYLIST}]}}
ARTIST_RESULT={"result":{"success":True,"artist":"Test Artist","uri":"spotify:artist:"+"d"*22}}
CONTROL_RESULT={"response_type":"action_done","data":{"success":[{"id":"media_player.test"}],"failed":[]}}

def tool(name,data):
    return SimpleNamespace(name=name,title=name,description=name,parameters=object(),
        annotations=object(),integration="test",async_call=AsyncMock(return_value=ToolResult(data)))

def output(name,data,error=False):
    return SimpleNamespace(role="tool_result",tool_name=name,result=ToolResult(data,error))

async def call(tool,args=None):
    return await tool.async_call(None,SimpleNamespace(tool_args=args or {}),None)

class MusicGuardTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        module=ModuleType("homeassistant.helpers.llm")
        module.Tool=Tool
        module.ToolResult=ToolResult
        mock=patch.dict(sys.modules,{"homeassistant.helpers.llm":module})
        mock.start()
        self.addCleanup(mock.stop)

    def chat(self,tools):
        chat=SimpleNamespace(content=[object()],extra_system_prompt="original",llm_api=object())
        async def provide(*args,**kwargs):
            chat.llm_api=SimpleNamespace(tools=list(tools))
        chat.async_provide_llm_data=provide
        return chat

    def tools(self):
        return [tool(guard.ARTIST,ARTIST_RESULT),tool(guard.LIBRARY,LIBRARY_RESULT),
            tool(guard.SEARCH,SEARCH_RESULT),tool(guard.PLAY,{"success":True}),
            tool("media_player__HassMediaPause",CONTROL_RESULT),
            tool("media_player__HassMediaUnpause",CONTROL_RESULT),
            tool("media_player__HassSetVolume",CONTROL_RESULT),
            tool("homeassistant__GetLiveContext",{"result":"Test player playing"}),
            tool("HassTurnOn",CONTROL_RESULT),tool("nabu_recall__calendar_create",{}),
            tool("script__unrelated",{}),tool("media_player__select_source",{})]

    def byname(self,tools):
        return {t.name:t for t in tools}

    async def test_artist_only_and_no_duplicate(self):
        tools=self.tools()
        chat=self.chat(tools)
        original=chat.async_provide_llm_data
        with guard.semantic_music_scope(chat,"play","artist"):
            await chat.async_provide_llm_data()
            used=chat.llm_api
            self.assertEqual([t.name for t in used.tools],[guard.ARTIST])
            self.assertFalse((await call(used.tools[0],{"artist":"Test Artist"})).error)
            await chat.async_provide_llm_data()
            self.assertTrue((await call(chat.llm_api.tools[0],{"artist":"Test Artist"})).error)
        tools[0].async_call.assert_awaited_once()
        self.assertIsNone(chat.llm_api)
        self.assertIs(chat.async_provide_llm_data,original)
        self.assertEqual([t.name for t in used.tools],[guard.ARTIST])

    async def test_library_read_excludes_playback_and_accepts_empty_library(self):
        tools=self.tools()
        tools[1].async_call.return_value=ToolResult({"result":{"count":0,"playlists":[]}})
        chat=self.chat(tools)
        with guard.semantic_music_scope(chat,"read","library"):
            await chat.async_provide_llm_data()
            self.assertEqual([t.name for t in chat.llm_api.tools],[guard.LIBRARY])
            self.assertFalse((await call(chat.llm_api.tools[0])).error)
        tools[3].async_call.assert_not_awaited()
        self.assertTrue(guard.semantic_music_result([output(guard.LIBRARY,{"result":{"count":0,"playlists":[]}})],"read","library"))

    async def test_playlist_must_come_from_current_library(self):
        tools=self.tools()
        chat=self.chat(tools)
        args=dict(PLAYER,media_content_id=PLAYLIST,media_content_type="playlist")
        with guard.semantic_music_scope(chat,"play","playlist"):
            await chat.async_provide_llm_data()
            scoped=self.byname(chat.llm_api.tools)
            self.assertEqual(set(scoped),{guard.LIBRARY,guard.PLAY})
            self.assertTrue((await call(scoped[guard.PLAY],args)).error)
            await call(scoped[guard.LIBRARY])
            self.assertTrue((await call(scoped[guard.PLAY],dict(args,media_content_id="spotify:playlist:"+"x"*22))).error)
            self.assertTrue((await call(scoped[guard.PLAY],dict(args,media_content_type="track"))).error)
            self.assertFalse((await call(scoped[guard.PLAY],args)).error)
            self.assertTrue((await call(scoped[guard.PLAY],args)).error)
        tools[3].async_call.assert_awaited_once()

    async def test_track_search_bound_to_player_and_type(self):
        tools=self.tools()
        chat=self.chat(tools)
        args=dict(PLAYER,media_content_id=TRACK,media_content_type="track")
        with guard.semantic_music_scope(chat,"play","track"):
            await chat.async_provide_llm_data()
            scoped=self.byname(chat.llm_api.tools)
            self.assertEqual(set(scoped),{guard.SEARCH,guard.PLAY})
            self.assertTrue((await call(scoped[guard.PLAY],args)).error)
            await call(scoped[guard.SEARCH],dict(PLAYER,search_query="Test Track"))
            for bad in (dict(args,player_name="Other player"),dict(args,media_content_type="album"),
                        dict(args,media_content_id=ALBUM),dict(args,media_content_id="https://example.com/audio"),
                        dict(args,media_content_id="spotify:track:"+"x"*22)):
                self.assertTrue((await call(scoped[guard.PLAY],bad)).error)
            self.assertFalse((await call(scoped[guard.PLAY],args)).error)
        tools[3].async_call.assert_awaited_once()

    async def test_nested_search_must_use_current_searchable_source(self):
        tools=self.tools()
        chat=self.chat(tools)
        with guard.semantic_music_scope(chat,"play","album"):
            await chat.async_provide_llm_data()
            scoped=self.byname(chat.llm_api.tools)
            nested=dict(PLAYER,search_query="Test album",within_media_content_id=ALBUM,within_media_content_type="album")
            self.assertTrue((await call(scoped[guard.SEARCH],nested)).error)
            await call(scoped[guard.SEARCH],dict(PLAYER,search_query="Test artist"))
            self.assertFalse((await call(scoped[guard.SEARCH],nested)).error)
            self.assertFalse((await call(scoped[guard.PLAY],dict(PLAYER,media_content_id=ALBUM,media_content_type="album"))).error)

    async def test_read_and_play_capabilities_never_mix(self):
        tools=self.tools()
        chat=self.chat(tools)
        with guard.semantic_music_scope(chat,"read","state"):
            await chat.async_provide_llm_data()
            self.assertEqual([t.name for t in chat.llm_api.tools],["homeassistant__GetLiveContext"])
        with guard.semantic_music_scope(chat,"control","pause"):
            await chat.async_provide_llm_data()
            self.assertEqual({t.name for t in chat.llm_api.tools},{"homeassistant__GetLiveContext","media_player__HassMediaPause"})
            pause=self.byname(chat.llm_api.tools)["media_player__HassMediaPause"]
            self.assertTrue((await call(pause,{})).error)
            self.assertFalse((await call(pause,{"name":"Test player"})).error)
            self.assertTrue((await call(pause,{"name":"Test player"})).error)

    async def test_timeout_consumes_write_attempt(self):
        tools=self.tools()
        tools[0].async_call.side_effect=TimeoutError()
        chat=self.chat(tools)
        with guard.semantic_music_scope(chat,"play","artist"):
            await chat.async_provide_llm_data()
            with self.assertRaises(TimeoutError):
                await call(chat.llm_api.tools[0],{"artist":"Test Artist"})
            self.assertTrue((await call(chat.llm_api.tools[0],{"artist":"Test Artist"})).error)
        tools[0].async_call.assert_awaited_once()

    async def test_missing_library_cannot_fallback_to_public_search(self):
        chat=self.chat([tool(guard.SEARCH,SEARCH_RESULT),tool(guard.PLAY,{"success":True})])
        with self.assertRaises(RuntimeError):
            with guard.semantic_music_scope(chat,"play","playlist"):
                await chat.async_provide_llm_data()
        self.assertIsNone(chat.llm_api)

    def test_result_contracts(self):
        artist=output(guard.ARTIST,ARTIST_RESULT)
        self.assertTrue(guard.semantic_music_result([artist],"play","artist"))
        self.assertFalse(guard.semantic_music_result([output(guard.ARTIST,{"result":{"success":False}})],"play","artist"))
        self.assertFalse(guard.semantic_music_result([artist,artist],"play","artist"))
        self.assertFalse(guard.semantic_music_result([artist,output("HassTurnOn",CONTROL_RESULT)],"play","artist"))
        play=output(guard.PLAY,{"success":True})
        search=output(guard.SEARCH,SEARCH_RESULT)
        library=output(guard.LIBRARY,LIBRARY_RESULT)
        self.assertTrue(guard.semantic_music_result([search,play],"play","track"))
        self.assertFalse(guard.semantic_music_result([play],"play","track"))
        self.assertFalse(guard.semantic_music_result([play,search],"play","track"))
        self.assertTrue(guard.semantic_music_result([library,play],"play","playlist"))
        self.assertFalse(guard.semantic_music_result([play],"play","playlist"))
        self.assertFalse(guard.semantic_music_result([library,output(guard.PLAY,{"success":False})],"play","playlist"))
        self.assertFalse(guard.semantic_music_result([output(guard.LIBRARY,{"result":{"count":2,"playlists":[]}})],"read","library"))
        self.assertTrue(guard.semantic_music_result([output("media_player__HassMediaPause",CONTROL_RESULT)],"control","pause"))

    def test_app_and_ha_modes_agree(self):
        tree=ast.parse((ROOT/"nabu_recall/intent_plan.py").read_text())
        node=next(n for n in tree.body if isinstance(n,ast.Assign) and
            any(isinstance(t,ast.Name) and t.id=="MUSIC_MODES" for t in n.targets))
        self.assertEqual(ast.literal_eval(node.value),guard.MODES)

@dataclass
class Assistant:
    role: str="assistant"
    content: str="Elindítottam."

class MusicConversationTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        tree=ast.parse((HA/"conversation.py").read_text())
        cls=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=="RecallAgent")
        node=next(n for n in cls.body if isinstance(n,ast.AsyncFunctionDef) and n.name=="_process_semantic_music")
        self.chat=SimpleNamespace(conversation_id="session",content=[object()],delta_listener=Mock())
        self.user=SimpleNamespace(text="Játssz le egy kis Pink Floydot!",conversation_id="session",
            context=object(),language="hu",device_id="device",satellite_id=None,extra_system_prompt=None)
        self.reply=SimpleNamespace(conversation_id="session",response=SimpleNamespace(async_set_speech=Mock()))
        self.agent=SimpleNamespace(hass=object(),_reminder_reply=Mock(side_effect=lambda u,s,c:(s,c)))
        self.outputs=[]
        self.scope=Mock(return_value=nullcontext())
        async def converse(*args,**kwargs):
            self.assertEqual(kwargs["text"],self.user.text)
            self.assertIs(kwargs["context"],self.user.context)
            self.chat.content.extend(self.outputs+[Assistant()])
            return self.reply
        self.converse=AsyncMock(side_effect=converse)
        env={"conversation":SimpleNamespace(async_converse=self.converse),
             "semantic_music_scope":self.scope,"semantic_music_result":guard.semantic_music_result,
             "suppress_nested_text":nullcontext,"extract_spoken_answer":lambda r:"Elindítottam.",
             "_replace_content":replace}
        exec(compile(ast.Module(body=[node],type_ignores=[]),"<actual semantic music>","exec"),env)
        self.fn=env[node.name]

    async def test_artist_result_confirmed(self):
        self.outputs=[output(guard.ARTIST,ARTIST_RESULT)]
        result=await self.fn(self.agent,self.user,"upstream",self.chat,"play","artist")
        self.assertIs(result,self.reply)
        self.reply.response.async_set_speech.assert_called_once_with("Elindítottam.")
        self.scope.assert_called_once_with(self.chat,"play","artist")
        self.converse.assert_awaited_once()

    async def test_old_or_missing_result_never_claims_playback(self):
        self.chat.content.append(output(guard.ARTIST,ARTIST_RESULT))
        await self.fn(self.agent,self.user,"upstream",self.chat,"play","artist")
        spoken=self.reply.response.async_set_speech.call_args.args[0]
        self.assertIn("nem igazolt",spoken)
        self.assertEqual(self.chat.content[-1].content,spoken)
        self.converse.assert_awaited_once()

    async def test_timeout_never_retries(self):
        self.converse.side_effect=TimeoutError()
        spoken,_=await self.fn(self.agent,self.user,"upstream",self.chat,"play","artist")
        self.assertIn("nem ellenőrizhető",spoken)
        self.converse.assert_awaited_once()

if __name__=="__main__":
    unittest.main()
