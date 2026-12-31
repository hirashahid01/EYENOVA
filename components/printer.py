"""A real 'Print report' button (calls the browser's print dialog)."""

from __future__ import annotations

import streamlit as st

_COMPONENT = st.components.v2.component(
    "eyenova_print",
    html='<button id="p" type="button">Print report</button>',
    css="""
button { font: 600 0.95rem var(--st-font, sans-serif); padding: .55rem 1.1rem; border-radius: 12px; cursor: pointer;
  color: #2A4041; background: rgba(255,255,255,.85); border: 1px solid rgba(52,79,80,.35); }
button:hover { border-color: #344F50; background: #fff; }
button:focus-visible { outline: 3px solid #DCCBA8; outline-offset: 2px; }
""",
    js="""
export default function (component) {
  const b = component.parentElement.querySelector("#p");
  if (b) b.onclick = () => window.print();
}
""",
)


def print_button(key: str = "print_report") -> None:
    _COMPONENT(key=key, height="content")
