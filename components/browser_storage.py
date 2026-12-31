"""Browser-local screening history (no account) using window.localStorage.

Implemented as an inline Streamlit Custom Component v2. History never leaves
the user's browser except to be shown in this app session; clearing browser
data removes it.

Protocol
* Python -> JS (``data``): an optional pending ``save`` {nonce, session}, an
  optional ``delete`` {nonce, id}, an optional ``clear`` nonce and ``sig``,
  Python's signature of the history it already has.
* JS -> Python (state ``history``): the stored list, sent only when it
  differs from ``sig`` (prevents rerun loops).
* Each nonce is processed once; processed nonces are remembered in
  localStorage so remounting the component does not repeat an action.
"""

from __future__ import annotations

import uuid

import streamlit as st

from components.keypad import component_value

KEY = "eyenova_browser_store"

_JS = """
const STORE = "eyenova_history_v1";
const DONE = "eyenova_done_nonces_v1";

function readJSON(name, fallback) {
  try { return JSON.parse(window.localStorage.getItem(name) || "null") ?? fallback; }
  catch (e) { return fallback; }
}
function signature(list) {
  return list.length + ":" + (list.length ? list[list.length - 1].id : "");
}

export default function (component) {
  const { data, parentElement, setStateValue, setTriggerValue } = component;
  const status = parentElement.querySelector("#status");
  let history, done;
  try {
    window.localStorage.setItem("eyenova_probe", "1");
    history = readJSON(STORE, []);
    done = readJSON(DONE, []);
  } catch (e) {
    if (status) status.textContent = "Browser storage is unavailable (private mode or blocked).";
    setStateValue("error", "unavailable");
    return;
  }
  let changed = false;
  const act = (nonce, fn) => {
    if (!nonce || done.includes(nonce)) return false;
    fn(); done.push(nonce); changed = true; return true;
  };
  if (data && data.save) {
    if (act(data.save.nonce, () => {
      history = history.filter((s) => s.id !== data.save.session.id);
      history.push(data.save.session);
    })) setTriggerValue("saved", data.save.nonce);
  }
  if (data && data.delete) {
    act(data.delete.nonce, () => { history = history.filter((s) => s.id !== data.delete.id); });
  }
  if (data && data.clear) {
    act(data.clear, () => { history = []; });
  }
  if (changed) {
    window.localStorage.setItem(STORE, JSON.stringify(history));
    window.localStorage.setItem(DONE, JSON.stringify(done.slice(-200)));
  }
  if (status && data && data.show_status !== false) {
    status.textContent = history.length
      ? `${history.length} screening session(s) stored in this browser.`
      : "No screening sessions stored in this browser yet.";
  }
  if (!data || data.sig !== signature(history)) {
    setStateValue("history", history);
  }
}
"""

_COMPONENT = st.components.v2.component(
    "eyenova_browser_store",
    html='<div id="status" style="font-size:.85rem;color:var(--st-text-color);opacity:.75"></div>',
    js=_JS,
)


def _signature(history: list[dict]) -> str:
    return f"{len(history)}:{history[-1]['id'] if history else ''}"


def queue_save(session: dict) -> None:
    st.session_state["browser_pending"] = {"save": {"nonce": uuid.uuid4().hex, "session": session}}


def queue_delete(session_id: str) -> None:
    st.session_state["browser_pending"] = {"delete": {"nonce": uuid.uuid4().hex, "id": session_id}}


def queue_clear() -> None:
    st.session_state["browser_pending"] = {"clear": uuid.uuid4().hex}


def _on_saved() -> None:
    st.session_state["browser_last_saved"] = True


def browser_store(show_status: bool = True) -> list[dict]:
    """Mount the store and return the browser's history list (oldest first)."""
    history = list(component_value(KEY, "history") or [])
    pending = st.session_state.pop("browser_pending", None) or {}
    data = {"sig": _signature(history), "show_status": show_status, **pending}
    result = _COMPONENT(
        key=KEY,
        data=data,
        on_history_change=lambda: None,
        on_saved_change=_on_saved,
        on_error_change=lambda: None,
        height="content",
    )
    return list(getattr(result, "history", None) or history)
