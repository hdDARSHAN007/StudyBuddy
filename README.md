# Study Buddy AI

A tutoring chatbot built with LangGraph, Groq, Tavily and Streamlit. It explains step by step, uses a calculator for maths, searches the web only when needed (with source links), and remembers each conversation via thread IDs.

## Architecture
    START -> chatbot --(tool call?)--> tools (calculator | tavily_search) --> chatbot
                     \--(no tool)----> END

- app.py: Streamlit UI (chat, streaming, tool indicators, sources, new/clear conversation)
- main.py: stream_response() generator, error mapping, CLI
- graph.py: StateGraph + ToolNode + tools_condition + MemorySaver, system prompt, Grok model
- tools.py: safe AST-based calculator and Tavily search
- state.py: MessagesState-based state
- tests/: offline pytest suite using a fake chat model

## Setup (uv)
    uv init study-buddy-ai --bare --python 3.12
    cd study-buddy-ai
    uv add langchain langchain-core langgraph langchain-groq langchain-tavily streamlit python-dotenv
    uv add --dev pytest
    Copy-Item .env.example .env     (macOS/Linux: cp .env.example .env)

Existing checkout: just run `uv sync`.

## Environment variables
Put these in .env (never in code): GROQ_API_KEY (console.groq.com), TAVILY_API_KEY (tavily.com). Optional GROQ_MODEL (default llama-3.3-70b-versatile). Without a Tavily key the app runs without search.

## Run
    uv run streamlit run app.py
    uv run python main.py
    uv run pytest -v

## Tools
- Calculator: parses with Python's ast (never eval); supports arithmetic, sqrt, trig, logs, pi, e. Errors are returned as messages the model can explain.
- Tavily search: top 3 results; the prompt says to search only for current or uncertain facts. URLs appear under "Sources". On failure the model answers from its own knowledge with a caveat.

## Memory and checkpointing
The graph is compiled with MemorySaver, which saves message state per thread_id (config={"configurable": {"thread_id": ...}}). Reusing an ID restores history, so follow-ups work; different IDs are isolated. New/Clear conversation create a new ID. MemorySaver is in-memory only; use SqliteSaver or PostgresSaver for persistence.

## Streaming
graph.stream(..., stream_mode="messages") yields token chunks from the chatbot node; stream_response turns them into token/tool/sources/error events.

## Deployment
Streamlit Community Cloud: push to GitHub, point at app.py, add the two keys under Secrets (export deps with `uv export --no-dev --no-hashes -o requirements.txt`). Other hosts: `uv sync --no-dev && uv run streamlit run app.py --server.port $PORT --server.address 0.0.0.0`.