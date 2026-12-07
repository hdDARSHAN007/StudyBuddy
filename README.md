# Study Buddy AI

An AI tutor that explains homework step by step instead of just giving answers. It can do maths with a calculator tool, search the web for current information (with source links), and remember each conversation so follow-up questions work.

Live demo: <(https://studybuddy-mbxfnxkhzhphwzddamfu7y.streamlit.app/)>

## Features
- Patient, step-by-step tutoring through a chat interface
- Calculator tool for exact arithmetic, explained in simple steps
- Tavily web search used only when current or uncertain information is needed, with source links
- Conversation memory using LangGraph checkpointing, one isolated thread per conversation
- Streaming responses shown token by token
- Tool activity indicators ("Calculating...", "Searching the web...")
- New conversation and Clear conversation buttons
- Friendly handling of missing or invalid API keys, connection errors, rate limits, empty input, and tool failures

## Tech stack
| Area | Technology |
|---|---|
| Language | Python 3.12 |
| LLM | Groq (via langchain-groq), default model `openai/gpt-oss-120b` |
| Orchestration | LangChain and LangGraph |
| Web search | Tavily (langchain-tavily) |
| Memory | LangGraph MemorySaver |
| Frontend | Streamlit |
| Config | python-dotenv |
| Packaging | uv |
| Tests | pytest |

## Architecture

    START -> chatbot --(tool call?)--> tools (calculator | tavily_search) --> chatbot
                     \--(no tool)----> END

The graph is a `StateGraph` over `MessagesState`. The `chatbot` node calls the model with a tutoring system prompt. `tools_condition` routes to a `ToolNode` when the model requests a tool, and the tool result goes back to `chatbot` so it can explain it. When no tool is needed, the graph ends.

## Project structure
    study-buddy-ai/
      app.py            Streamlit UI: chat, streaming, tool indicators, sources, new/clear
      main.py           stream_response() generator, error mapping, terminal chat
      graph.py          StateGraph, ToolNode, tools_condition, MemorySaver, system prompt, model
      tools.py          Safe calculator and Tavily search tool
      state.py          MessagesState-based graph state
      tests/            Offline pytest suite using a fake chat model
      pyproject.toml    Dependencies and pytest config (uv)
      requirements.txt  Exported dependencies for hosts that expect it
      .env.example      Template for environment variables

## Setup
Install uv: https://docs.astral.sh/uv/getting-started/installation/

From scratch:

    uv init study-buddy-ai --bare --python 3.12
    cd study-buddy-ai
    uv add langchain langchain-core langgraph langchain-groq langchain-tavily streamlit python-dotenv
    uv add --dev pytest

From an existing checkout:

    uv sync

## Environment variables
Copy the template and fill in your keys (never commit `.env`):

    Copy-Item .env.example .env      (macOS/Linux: cp .env.example .env)

| Variable | Required | Description |
|---|---|---|
| `GROQ_API_KEY` | Yes | Key from https://console.groq.com |
| `TAVILY_API_KEY` | For web search | Key from https://tavily.com. Without it the app runs without search |
| `GROQ_MODEL` | No | Chat model with tool support. Default `openai/gpt-oss-120b`. If you get a "model not found" error, pick another model your Groq account can use |

Keys are read on the server only and are never sent to the browser.

## Run

    uv run streamlit run app.py     # web app at http://localhost:8501
    uv run python main.py           # terminal chat
    uv run pytest -v                # tests (no API keys needed)

## How the tools work
**Calculator.** Expressions are parsed with Python's `ast` module and evaluated by a small whitelist, never with `eval`. It supports `+ - * / // % **` (and `^` as power), parentheses, `sqrt`, `sin`, `cos`, `tan`, `log`, `log10`, `exp`, `factorial`, `abs`, `round`, `pi` and `e`. Errors such as division by zero or unsupported syntax come back as messages the model can explain to the student.

**Web search.** Tavily returns the top 3 results. The system prompt tells the model to search only for current events or facts that need verification, not for stable textbook knowledge. Result URLs are extracted and shown under "Sources". If search fails, the app tells the user and the model answers from its own knowledge with a caveat.

## Memory and checkpointing
The graph is compiled with `MemorySaver`. After each step it saves the full message state under a `thread_id` passed in the config:

    {"configurable": {"thread_id": "<id>"}}

Calling the graph again with the same ID restores that conversation, so follow-ups like "explain that more simply" work without repeating context. Different IDs are fully isolated. The New and Clear conversation buttons create a fresh ID.

`MemorySaver` keeps data in process memory only, so history is lost when the app restarts. For persistence, swap in `SqliteSaver` or `PostgresSaver` in `graph.py`.

## Streaming
`graph.stream(..., stream_mode="messages")` yields message chunks from the `chatbot` node. `stream_response()` converts them into `token`, `tool`, `sources` and `error` events, which the UI renders progressively.

## Testing
`tests/test_study_buddy.py` runs offline with a fake chat model, so it needs no API keys or network. It covers:
- a normal question
- calculator logic, including bad and unsafe input
- routing through the calculator tool
- routing through a search tool and extracting sources
- memory and isolation between threads
- incremental streaming
- empty input and error messages

Live behaviour (real Groq and Tavily calls) should be checked manually:
1. "Explain photosynthesis simply" gives a plain answer with no tool.
2. "What is (1234*56)/7 + sqrt(81)?" shows "Calculating...".
3. "Who won the most recent Nobel Prize in Physics?" shows "Searching the web..." and sources.
4. "Explain that more simply" uses memory.
5. After New conversation, "What did I just ask?" has no memory of the old thread.

## Deployment (Streamlit Community Cloud)
1. Export dependencies: `uv export --no-dev --no-hashes -o requirements.txt`
2. Push to GitHub. Make sure `.env` is not committed.
3. At https://share.streamlit.io choose Create app, select the repo and branch, and set the main file to `app.py`.
4. In Advanced settings, choose Python 3.12 and add secrets in TOML format:

        GROQ_API_KEY = "your_key"
        TAVILY_API_KEY = "your_key"
        GROQ_MODEL = "openai/gpt-oss-120b"

5. Deploy.

Notes:
- A public app spends your API quota. Restrict viewers under Settings > Sharing, and set usage limits in the Groq and Tavily dashboards.
- Conversation history resets whenever the app restarts or sleeps.
- Groq's free tier has low rate limits. The app shows a friendly message when they are hit.

Other hosts:

    uv sync --no-dev
    uv run streamlit run app.py --server.port $PORT --server.address 0.0.0.0

## Troubleshooting
| Message | Fix |
|---|---|
| Invalid or missing API key | Check `GROQ_API_KEY` in `.env` (or Streamlit secrets) |
| Model not found | Set `GROQ_MODEL` to a model your Groq account can use |
| Rate limit reached | Wait a minute, or use a smaller model |
| Could not reach the AI service | Check your internet connection |