"""Remember calibration and disclaimer acknowledgement across page reloads.

Streamlit session state is lost when the browser page is refreshed, which would
force users to re-calibrate after every reload. This tiny CCv2 component mirrors
those two preferences into ``window.localStorage`` on the user's device and
restores them on the next load.
"""

from __future__ import annotations

import streamlit as st

from components.keypad import component_value
from components.theme import browser_theme, is_dark

KEY = "eyenova_prefs"

_JS = """
const STORE = "eyenova_prefs_v1";
function sortKeys(v) {
  if (Array.isArray(v)) return v.map(sortKeys);
  if (v && typeof v === "object") {
    return Object.keys(v).sort().reduce((o, k) => { o[k] = sortKeys(v[k]); return o; }, {});
  }
  return v;
}
const same = (a, b) => JSON.stringify(sortKeys(a || {})) === JSON.stringify(sortKeys(b || {}));

function pageIsDark(el) {
  const c = document.createElement("canvas").getContext("2d");
  c.fillStyle = getComputedStyle(el).getPropertyValue("--st-background-color").trim() || "#0E1013";
  c.fillRect(0, 0, 1, 1);
  const [r, g, b] = c.getImageData(0, 0, 1, 1).data;
  return 0.299 * r + 0.587 * g + 0.114 * b < 128;
}

export default function (component) {
  const { data, setStateValue, parentElement } = component;
  const host = parentElement.host || parentElement;
  const dark = pageIsDark(host);
  if (data && dark !== data.dark) setStateValue("theme", { told: data.told, dark });
  let stored = {};
  try { stored = JSON.parse(window.localStorage.getItem(STORE) || "{}") || {}; } catch (e) { return; }
  const incoming = (data && data.prefs) || {};
  const merged = { ...stored };
  for (const [k, v] of Object.entries(incoming)) { if (v !== null && v !== undefined) merged[k] = v; }
  if (!same(merged, stored)) {
    try { window.localStorage.setItem(STORE, JSON.stringify(merged)); } catch (e) {}
  }
  if (!same(merged, data && data.known)) setStateValue("prefs", merged);
}
"""

_COMPONENT = st.components.v2.component("eyenova_prefs", html="<span></span>", js=_JS)


def _restore() -> None:
    """Runs before the page script: copy stored prefs into session state."""
    prefs = component_value(KEY, "prefs") or {}
    if prefs.get("calibration") and not st.session_state.get("calibration"):
        st.session_state.calibration = prefs["calibration"]
    if prefs.get("disclaimer_ack"):
        st.session_state.disclaimer_ack = True


def sync_prefs() -> None:
    """Mount once per run (in the sidebar) to save and restore preferences."""
    known = component_value(KEY, "prefs") or {}
    prefs = {
        "calibration": st.session_state.get("calibration"),
        "disclaimer_ack": True if st.session_state.get("disclaimer_ack") else None,
    }
    _COMPONENT(key=KEY, data={"prefs": prefs, "known": known, "dark": is_dark(), "told": browser_theme()},
               on_prefs_change=_restore, on_theme_change=lambda: None, height="content")
