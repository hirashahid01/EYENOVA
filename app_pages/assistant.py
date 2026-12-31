import streamlit as st

from ai.assistant import answer
from ai.nlp import TRIAGE_TEXT
from components.ui import footer, page_header, page_theme
from utils.state import get_results

page_theme("dark")
page_header("AI assistant", "Ask about your eyes, the tests, your results or how the AI works.", "info", "teal", variant="dark",
            art="badge:question")

SUGGESTIONS = ["What do my results mean?", "Which AI is used in this project?", "How accurate is the AI?",
               "What is astigmatism?", "When should I see an eye doctor?"]
chat: list[dict] = st.session_state.setdefault("chat", [])


def _ask(question: str) -> None:
    r = answer(question, get_results(), st.session_state.get("patient"))
    chat.append({"role": "user", "text": question})
    chat.append({"role": "assistant", "text": r.text, "page": r.page, "label": r.page_label, "urgent": r.urgent,
                 "symptoms": r.symptoms, "topic": r.topic, "score": r.score})


def _pick() -> None:
    choice = st.session_state.get("chat_pick")
    if choice:
        _ask(choice)
        st.session_state.chat_pick = None


with st.container(key="glass_chat"):
    with st.chat_message("assistant", avatar=":material/neurology:"):
        st.markdown("Hello! I'm EyeNova's assistant. I find checked answers by meaning. I can't diagnose.")
    for i, m in enumerate(chat):
        with st.chat_message(m["role"], avatar=":material/neurology:" if m["role"] == "assistant" else ":material/person:"):
            if m.get("urgent"):
                box = st.error if m["urgent"] == "emergency" else st.warning
                box(f"You mentioned: {', '.join(m['symptoms']).lower()}. {TRIAGE_TEXT[m['urgent']]}", icon=":material/emergency:")
            if not (m.get("urgent") and m["text"] == TRIAGE_TEXT[m["urgent"]]):
                st.markdown(m["text"])
            if m.get("page"):
                st.page_link(f"app_pages/{m['page']}.py", label=m["label"], icon=":material/arrow_forward:")
            if m["role"] == "assistant" and m["topic"] not in ("unknown", "urgent", "my_results", "hello", "thanks"):
                st.caption(f"Match: {m['score'] * 100:.0f}%")
    st.pills("Try one", SUGGESTIONS, key="chat_pick", on_change=_pick)
    if question := st.chat_input("Type your question", max_chars=500, key="chat_input"):
        _ask(question)
        st.rerun()
if chat and st.button("Clear chat", icon=":material/delete_sweep:", key="chat_clear"):
    chat.clear()
    st.rerun()
st.caption("For information only. The chat is not saved and stays on this computer.")
footer()
