"""Assistant page: ask questions about the grid and your latest schedule."""
import os
import streamlit as st
from backend.assistant import ask
from backend.emissions import grid_summary


def _secret(name: str) -> str:
    try:
        return st.secrets.get(name, "") or os.environ.get(name, "")
    except Exception:  # no secrets file
        return os.environ.get(name, "")


def render(ctx):
    st.title("Assistant")
    gk, ok = _secret("GEMINI_API_KEY"), _secret("OPENAI_API_KEY")
    st.caption("Answers use only your current grid data and latest schedule. " +
               ("AI mode on." if (gk or ok) else "Built-in mode. Add a GEMINI_API_KEY or OPENAI_API_KEY secret for AI answers."))
    df = ctx["df"]
    grid = grid_summary(df, 2)
    ts = df["timestamp"].tolist()
    res = st.session_state.get("result")
    if res:
        ts = res["ts"]

    st.session_state.setdefault("chat", [{"role": "assistant", "content":
        "Hi! Ask me when the grid is cleanest, how much you saved, or which jobs benefited most."}])
    for m in st.session_state.chat:
        with st.chat_message(m["role"]):
            st.write(m["content"])
    q = st.chat_input("Ask about your schedule or the grid...")
    if q:
        st.session_state.chat.append({"role": "user", "content": q})
        with st.chat_message("user"):
            st.write(q)
        with st.chat_message("assistant"):
            with st.spinner("Thinking..."):
                ans, src = ask(q, res, grid, ts, gk, ok,
                               _secret("GEMINI_MODEL") or "gemini-2.0-flash", _secret("OPENAI_MODEL") or "gpt-4o-mini")
            st.write(ans)
            st.caption(f"Source: {src}")
        st.session_state.chat.append({"role": "assistant", "content": ans})
