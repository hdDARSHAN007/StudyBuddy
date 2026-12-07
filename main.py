"""Backend helpers (streaming, error mapping) + a simple CLI: python main.py"""
import json
import uuid

from dotenv import load_dotenv
from langchain_core.messages import AIMessageChunk, HumanMessage, ToolMessage

load_dotenv()

TOOL_LABELS = {"calculator": "Calculating...", "tavily_search": "Searching the web..."}


def friendly_error(exc: Exception) -> str:
    text = f"{type(exc).__name__} {exc}".lower()
    if any(k in text for k in ("401", "403", "invalid api key", "incorrect api key",
                               "authentication", "unauthorized", "not set")):
        return "Invalid or missing API key. Check GROQ_API_KEY in your .env file."
    if any(k in text for k in ("connect", "timeout", "timed out", "network", "dns")):
        return "Could not reach the AI service. Check your internet connection and retry."
    if "429" in text or "rate limit" in text:
        return "Rate limit reached. Please wait a moment and try again."
    return f"Something went wrong: {exc}"


def extract_sources(content) -> list[dict]:
    """Pull {title,url} from a Tavily tool result."""
    try:
        data = json.loads(content) if isinstance(content, str) else content
        return [{"title": r.get("title", r["url"]), "url": r["url"]}
                for r in data.get("results", []) if r.get("url")]
    except Exception:  # noqa: BLE001
        return []


def stream_response(graph, text: str, thread_id: str):
    """Yield ('token', str) | ('tool', label) | ('sources', list) | ('error', str)."""
    if not text or not text.strip():
        yield ("error", "Please type a question first.")
        return
    cfg = {"configurable": {"thread_id": thread_id}}
    try:
        for chunk, meta in graph.stream({"messages": [HumanMessage(text.strip())]},
                                        cfg, stream_mode="messages"):
            if isinstance(chunk, AIMessageChunk) and meta.get("langgraph_node") == "chatbot":
                for tc in chunk.tool_call_chunks:
                    if tc.get("name") in TOOL_LABELS:
                        yield ("tool", TOOL_LABELS[tc["name"]])
                if isinstance(chunk.content, str) and chunk.content:
                    yield ("token", chunk.content)
            elif isinstance(chunk, ToolMessage):
                if chunk.status == "error":
                    yield ("tool", f"{chunk.name} failed; continuing without it.")
                elif chunk.name == "tavily_search":
                    src = extract_sources(chunk.content)
                    if src:
                        yield ("sources", src)
    except Exception as exc:  # noqa: BLE001
        yield ("error", friendly_error(exc))


def new_thread_id() -> str:
    return uuid.uuid4().hex


if __name__ == "__main__":
    from graph import build_graph
    try:
        graph = build_graph()
    except Exception as e:  # noqa: BLE001
        raise SystemExit(friendly_error(e))
    tid = new_thread_id()
    print("Study Buddy CLI. Type 'new' for a new conversation, 'quit' to exit.")
    while (q := input("\nYou: ")).lower() not in ("quit", "exit"):
        if q.lower() == "new":
            tid = new_thread_id(); print("(new conversation)"); continue
        print("Buddy: ", end="", flush=True)
        for kind, val in stream_response(graph, q, tid):
            if kind == "token": print(val, end="", flush=True)
            elif kind == "tool": print(f"\n[{val}]\n", end="")
            elif kind == "sources": print("\nSources:", *[s["url"] for s in val], sep="\n- ")
            else: print(f"\n[error] {val}")
        print()