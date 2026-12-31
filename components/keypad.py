"""Keyboard answers for tests taken at a distance (wireless keyboard / remote).

A tiny CCv2 component that listens for allowed keys on the page and reports
each press as a one-shot trigger. Key presses in text fields are ignored.
"""

from __future__ import annotations

from typing import Callable

import streamlit as st

_JS = """
const listeners = new WeakMap();
export default function (component) {
  const { data, parentElement, setTriggerValue } = component;
  const allowed = (data && data.allowed) || [];
  const hint = parentElement.querySelector("#hint");
  if (hint) hint.textContent = data && data.hint ? data.hint : "";
  const old = listeners.get(parentElement);
  if (old) document.removeEventListener("keydown", old);
  const handler = (e) => {
    const t = e.composedPath ? e.composedPath()[0] : e.target;
    if (t && (t.tagName === "INPUT" || t.tagName === "TEXTAREA" || t.isContentEditable)) return;
    const k = e.key.length === 1 ? e.key.toUpperCase() : e.key;
    if (!allowed.includes(k) || e.repeat) return;
    e.preventDefault();
    setTriggerValue("pressed", { key: k, t: Date.now() });
  };
  document.addEventListener("keydown", handler);
  listeners.set(parentElement, handler);
  return () => { document.removeEventListener("keydown", handler); listeners.delete(parentElement); };
}
"""

_COMPONENT = st.components.v2.component(
    "eyenova_keypad",
    html='<div id="hint" style="font-size:.8rem;color:#5F6368"></div>',
    js=_JS,
)


def component_value(key: str, name: str):
    """Read a CCv2 state/trigger value from Session State (attribute or mapping style)."""
    obj = st.session_state.get(key)
    if obj is None:
        return None
    value = getattr(obj, name, None)
    if value is None and hasattr(obj, "get"):
        value = obj.get(name)
    return value


def keypad(allowed: list[str], *, key: str, hint: str, on_press: Callable[[str], None]) -> None:
    """Call ``on_press(key_name)`` (before the script body runs) for each allowed key press."""

    def _callback() -> None:
        value = component_value(key, "pressed")
        if value and value.get("key"):
            on_press(value["key"])

    _COMPONENT(key=key, data={"allowed": allowed, "hint": hint}, on_pressed_change=_callback, height="content")
