"""Offline tests using a fake chat model (no API keys). Run: uv run pytest -v"""
import json
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

import pytest
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage
from langchain_core.tools import tool

from graph import build_graph
from main import stream_response, friendly_error
from tools import safe_calculate, calculator


import re
from langchain_core.messages import AIMessageChunk
from langchain_core.outputs import ChatGenerationChunk


class FakeLLM(GenericFakeChatModel):
    def bind_tools(self, tools, **kw):
        return self

    def _stream(self, messages, stop=None, run_manager=None, **kwargs):
        msg = next(self.messages)
        if msg.tool_calls:
            yield ChatGenerationChunk(message=AIMessageChunk(
                content=msg.content,
                tool_call_chunks=[{"name": tc["name"], "args": json.dumps(tc["args"]),
                                   "id": tc["id"], "index": i}
                                  for i, tc in enumerate(msg.tool_calls)]))
        else:
            for word in re.split(r"(\s)", msg.content):
                yield ChatGenerationChunk(message=AIMessageChunk(content=word))


def make(msgs, tools=None):
    return build_graph(FakeLLM(messages=iter(msgs)), tools or [calculator])


def collect(g, text, tid):
    out = list(stream_response(g, text, tid))
    return out, "".join(v for k, v in out if k == "token")


def test_normal_question():
    _, text = collect(make([AIMessage(content="Photosynthesis makes sugar from light.")]), "What is photosynthesis?", "a")
    assert "Photosynthesis" in text


def test_calculator_tool_unit():
    assert safe_calculate("(12+8)*3/4") == "15.0"
    assert safe_calculate("2^10") == "1024"
    assert safe_calculate("1/0").startswith("Error")
    assert safe_calculate("__import__('os')").startswith("Error")


def test_calculator_routing():
    call = AIMessage(content="", tool_calls=[{"name": "calculator", "args": {"expression": "6*7"}, "id": "1"}])
    g = make([call, AIMessage(content="6 times 7 is 42.")])
    events, text = collect(g, "6*7?", "c")
    assert ("tool", "Calculating...") in events and "42" in text


def test_search_tool_and_sources():
    @tool
    def tavily_search(query: str) -> str:
        """fake search"""
        return json.dumps({"results": [{"title": "NASA", "url": "https://nasa.gov"}]})
    call = AIMessage(content="", tool_calls=[{"name": "tavily_search", "args": {"query": "x"}, "id": "1"}])
    events, text = collect(make([call, AIMessage(content="Done.")], [calculator, tavily_search]), "news?", "s")
    assert ("sources", [{"title": "NASA", "url": "https://nasa.gov"}]) in events


def test_memory_and_thread_isolation():
    g = make([AIMessage(content="r1"), AIMessage(content="r2"), AIMessage(content="r3")])
    collect(g, "My name is Ana", "t1"); collect(g, "follow-up", "t1"); collect(g, "other", "t2")
    n1 = len(g.get_state({"configurable": {"thread_id": "t1"}}).values["messages"])
    n2 = len(g.get_state({"configurable": {"thread_id": "t2"}}).values["messages"])
    assert (n1, n2) == (4, 2)


def test_streaming_is_incremental():
    events, _ = collect(make([AIMessage(content="one two three four")]), "hi", "st")
    assert sum(1 for k, _ in events if k == "token") > 1


def test_empty_input_and_errors():
    assert list(stream_response(make([]), "   ", "e"))[0][0] == "error"
    assert "API key" in friendly_error(Exception("401 invalid api key"))
    assert "connection" in friendly_error(ConnectionError("connect failed")).lower()