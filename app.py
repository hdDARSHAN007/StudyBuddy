"""Streamlit frontend for Study Buddy AI."""
import streamlit as st
from dotenv import load_dotenv

load_dotenv()
from graph import build_graph  # noqa: E402
from main import friendly_error, new_thread_id, stream_response  # noqa: E402

st.set_page_config(page_title="Study Buddy AI", page_icon=":books:", layout="centered")


@st.cache_resource
def get_graph():
    return build_graph()  # one MemorySaver shared across reruns


def init():
    st.session_state.setdefault("thread_id", new_thread_id())
    st.session_state.setdefault("history", [])


def render(msg):
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])
        if msg.get("sources"):
            with st.expander("Sources"):
                for s in msg["sources"]:
                    st.markdown(f"- [{s['title']}]({s['url']})")


init()
st.title(":books: Study Buddy AI")
st.caption("A patient tutor with a calculator and web search.")

with st.sidebar:
    st.subheader("Conversations")
    st.code(st.session_state.thread_id[:8], language=None)
    if st.button("New conversation", use_container_width=True):
        st.session_state.thread_id = new_thread_id()  # fresh memory thread
        st.session_state.history = []
        st.rerun()
    if st.button("Clear conversation", use_container_width=True):
        # MemorySaver can't selectively delete; a new thread id == empty memory.
        st.session_state.thread_id = new_thread_id()
        st.session_state.history = []
        st.rerun()

try:
    graph = get_graph()
except Exception as e:  # noqa: BLE001
    st.error(friendly_error(e))
    st.stop()

for m in st.session_state.history:
    render(m)

if prompt := st.chat_input("Ask a homework question..."):
    if not prompt.strip():
        st.warning("Please type a question.")
        st.stop()
    user_msg = {"role": "user", "content": prompt}
    st.session_state.history.append(user_msg)
    render(user_msg)
    with st.chat_message("assistant"):
        status, box = st.empty(), st.empty()
        text, sources = "", []
        for kind, val in stream_response(graph, prompt, st.session_state.thread_id):
            if kind == "token":
                status.empty(); text += val; box.markdown(text + " |")
            elif kind == "tool":
                status.info(val)
            elif kind == "sources":
                sources += val
            else:
                status.empty(); text = text or f"Error: {val}"
        status.empty(); box.markdown(text)
        if sources:
            with st.expander("Sources"):
                for s in sources:
                    st.markdown(f"- [{s['title']}]({s['url']})")
    st.session_state.history.append({"role": "assistant", "content": text, "sources": sources})