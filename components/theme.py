"""EyeNova AI theme tokens — the single source of truth for site colours.

Two complete website modes (chosen by the site owner in .streamlit/config.toml):
  * Obsidian Pearl Elite — dark, luxury (default)
  * Silver Champagne     — light, sophisticated

Four area palettes give each part of the site its own accent colours on top of the mode:
  * Champagne Grey  — homepage (elegant)
  * Platinum Teal   — main website pages and test set-up (medical premium)
  * Titanium Aqua   — AI dashboard and AI analysis (futuristic)
  * Graphite Silver — results, reports, history and patient records (professional)

Eye-test stimuli never use these colours: they always sit on a plain white screen.
"""

from __future__ import annotations

import streamlit as st

MODES = {
    "silver_champagne": {  # light
        "bg": "#F5F3EE", "bg2": "#E9E5DC", "surface": "#FFFFFF", "surface2": "#FAF8F4", "border": "#E2DDD2",
        "text": "#2B2F33", "muted": "#6E7378", "glass": "rgba(255,255,255,.74)", "glass_strong": "rgba(255,255,255,.92)",
        "shadow": "0 12px 32px rgba(43,47,51,.08)", "shadow_lg": "0 22px 50px rgba(43,47,51,.12)",
        "wave1": "C9CCD1", "wave2": "D9C7A3", "silver": "#C9CCD1", "champagne": "#D9C7A3",
    },
    "obsidian_pearl": {  # dark
        "bg": "#0E1013", "bg2": "#15181D", "surface": "#171A1F", "surface2": "#1F242B", "border": "#2C323A",
        "text": "#E9E6DF", "muted": "#A3A7AD", "glass": "rgba(23,26,31,.80)", "glass_strong": "rgba(31,36,43,.94)",
        "shadow": "0 14px 36px rgba(0,0,0,.45)", "shadow_lg": "0 24px 56px rgba(0,0,0,.55)",
        "wave1": "2C323A", "wave2": "CDB78A", "silver": "#8E949B", "champagne": "#CDB78A",
    },
}

AREAS = {
    "platinum_teal": {
        "light": {"primary": "#2F6F73", "primary2": "#24585B", "on": "#FFFFFF", "accent": "#5E9EA0",
                  "highlight": "#C9D3D6", "soft": "#E4ECED", "heading": "#24494C"},
        "dark": {"primary": "#6FB3B6", "primary2": "#4E9497", "on": "#0E1013", "accent": "#8CC3C5",
                 "highlight": "#AEB8BC", "soft": "#1E2A2C", "heading": "#F4F1EA"},
    },
    "champagne_grey": {
        "light": {"primary": "#4A4E54", "primary2": "#383B40", "on": "#FFFFFF", "accent": "#8A8F96",
                  "highlight": "#D4C29C", "soft": "#EFEAE0", "heading": "#383B40"},
        "dark": {"primary": "#D4C29C", "primary2": "#BFA97C", "on": "#16181B", "accent": "#A9ADB3",
                 "highlight": "#E6D9BC", "soft": "#26241F", "heading": "#F4F1EA"},
    },
    "titanium_aqua": {
        "light": {"primary": "#237A85", "primary2": "#1B5F68", "on": "#FFFFFF", "accent": "#3FB6C3",
                  "highlight": "#8C969C", "soft": "#E2F2F4", "heading": "#1B4F57"},
        "dark": {"primary": "#4FC3CF", "primary2": "#36A3AF", "on": "#0B1418", "accent": "#7FD8E0",
                 "highlight": "#9AA4AA", "soft": "#17262A", "heading": "#EAF7F8"},
    },
    "graphite_silver": {
        "light": {"primary": "#3A3F45", "primary2": "#2A2E33", "on": "#FFFFFF", "accent": "#7D848C",
                  "highlight": "#BFC4CA", "soft": "#ECEEF0", "heading": "#2A2E33"},
        "dark": {"primary": "#C3C8CE", "primary2": "#A9AFB6", "on": "#121417", "accent": "#8E959D",
                 "highlight": "#D9DDE1", "soft": "#22262B", "heading": "#F4F1EA"},
    },
}

# Old page-theme names (used by pages) -> area palette
AREA_FOR_PAGE_THEME = {
    "home": "champagne_grey",
    "glass": "platinum_teal", "aqua": "platinum_teal", "amber": "platinum_teal", "clinical": "platinum_teal",
    "dark": "titanium_aqua",
    "premium": "graphite_silver",
}


def browser_theme() -> str | None:
    """What Streamlit says about the theme. On a first visit this can be the Windows setting, not the theme shown."""
    try:
        return st.context.theme.type
    except Exception:
        return None


def is_dark() -> bool:
    """True when the page is dark. components/prefs.py reports what the browser really shows if this is wrong."""
    from components.keypad import component_value

    seen = component_value("eyenova_prefs", "theme")
    if not seen:
        return True  # the site theme in .streamlit/config.toml
    if seen.get("told") == browser_theme():
        return bool(seen.get("dark"))
    return browser_theme() != "light"  # the visitor has just switched theme


def mode_css() -> str:
    m = MODES["obsidian_pearl" if is_dark() else "silver_champagne"]
    return (
        ":root{"
        f"--en-bg:{m['bg']};--en-bg2:{m['bg2']};--en-surface:{m['surface']};--en-surface2:{m['surface2']};"
        f"--en-border:{m['border']};--en-text:{m['text']};--en-muted:{m['muted']};--en-glass:{m['glass']};"
        f"--en-glass-strong:{m['glass_strong']};--en-shadow:{m['shadow']};--en-shadow-lg:{m['shadow_lg']};"
        f"--en-silver:{m['silver']};--en-champagne:{m['champagne']};"
        "}"
        ".stApp{background-image:url(\"data:image/svg+xml;utf8,%3Csvg xmlns='http://www.w3.org/2000/svg' width='1600' "
        "height='900' viewBox='0 0 1600 900' preserveAspectRatio='none'%3E%3Cpath d='M0 650 C 320 570 560 770 900 700 S 1400 "
        f"580 1600 650 L1600 900 L0 900 Z' fill='%23{m['wave1']}' fill-opacity='0.35'/%3E%3Cpath d='M1080 0 C 1240 120 1420 "
        f"90 1600 40 L1600 0 Z' fill='%23{m['wave2']}' fill-opacity='0.30'/%3E%3C/svg%3E\"),"
        f"radial-gradient(900px 500px at 100% -5%,{m['champagne']}33,transparent 60%),"
        f"radial-gradient(900px 500px at -10% 30%,{m['silver']}2E,transparent 60%) !important;"
        "background-repeat:no-repeat !important;background-size:100% 100vh,auto,auto !important;"
        "background-attachment:fixed,scroll,scroll !important;}"
    )


def area_css(area: str) -> str:
    a = AREAS[area]["dark" if is_dark() else "light"]
    return (
        ":root{"
        f"--en-primary:{a['primary']};--en-primary2:{a['primary2']};--en-on-primary:{a['on']};"
        f"--en-accent:{a['accent']};--en-highlight:{a['highlight']};--en-soft:{a['soft']};--en-heading:{a['heading']};"
        "}"
    )


def colour(name: str, area: str = "platinum_teal") -> str:
    """A token value for Python-drawn graphics (charts, icons) in the current mode."""
    a = AREAS[area]["dark" if is_dark() else "light"]
    if name in a:
        return a[name]
    return MODES["obsidian_pearl" if is_dark() else "silver_champagne"][name]
