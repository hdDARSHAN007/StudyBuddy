"""LangGraph workflow: START -> chatbot -> (tools -> chatbot)* -> END."""
import os

from langchain_core.messages import SystemMessage
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.prebuilt import ToolNode, tools_condition

from state import StudyState
from tools import get_tools

SYSTEM_PROMPT = """You are Study Buddy, a patient, encouraging tutor.
- Explain step by step and help the student understand; don't just dump answers.
- Use the `calculator` tool for ANY arithmetic, then explain the steps simply.
- Use `tavily_search` only for current information or facts needing verification,
  never for stable knowledge. When you do, summarise in student-friendly language
  and list the source URLs at the end.
- If a tool fails, say so and answer from your own knowledge with a caveat.
- Use earlier messages for follow-ups."""


def make_llm():
    from langchain_groq import ChatGroq
    key = os.getenv("GROQ_API_KEY")
    if not key:
        raise ValueError("GROQ_API_KEY is not set. Copy .env.example to .env.")
    return ChatGroq(model=os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile"),
                    api_key=key, temperature=0.3, streaming=True)

def build_graph(llm=None, tools=None, checkpointer=None):
    tools = tools if tools is not None else get_tools()
    llm = llm or make_llm()
    llm_with_tools = llm.bind_tools(tools)

    def chatbot(state: StudyState):
        msgs = [SystemMessage(content=SYSTEM_PROMPT)] + state["messages"]
        return {"messages": [llm_with_tools.invoke(msgs)]}

    g = StateGraph(StudyState)
    g.add_node("chatbot", chatbot)
    g.add_node("tools", ToolNode(tools))
    g.add_edge(START, "chatbot")
    g.add_conditional_edges("chatbot", tools_condition)  # -> "tools" or END
    g.add_edge("tools", "chatbot")
    return g.compile(checkpointer=checkpointer or MemorySaver())