"""Reusable EyeNova AI interface pieces (design system wrappers)."""

from __future__ import annotations

import html

import streamlit as st

from config.settings import ASSETS_DIR, DISCLAIMER, URGENT_CARE

ICONS = {
    "eye": '<path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"/><circle cx="12" cy="12" r="3"/>',
    "grid": '<rect x="3" y="3" width="18" height="18" rx="2"/><path d="M3 9h18M3 15h18M9 3v18M15 3v18"/>',
    "drop": '<path d="M12 2.7l5.7 5.6a8 8 0 1 1-11.4 0z"/>',
    "contrast": '<circle cx="12" cy="12" r="9"/><path d="M12 3a9 9 0 0 1 0 18z" fill="currentColor"/>',
    "dial": '<circle cx="12" cy="12" r="9"/><path d="M12 3v18M3 12h18M5.6 5.6l12.8 12.8M18.4 5.6L5.6 18.4"/>',
    "card": '<rect x="2" y="5" width="20" height="14" rx="2"/><path d="M2 10h20"/>',
    "camera": '<path d="M23 7l-7 5 7 5V7z"/><rect x="1" y="5" width="15" height="14" rx="2"/>',
    "chart": '<path d="M3 3v18h18"/><path d="M7 15l4-4 3 3 5-6"/>',
    "shield": '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>',
    "user": '<circle cx="12" cy="8" r="4"/><path d="M4 21a8 8 0 0 1 16 0"/>',
    "book": '<path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20V3H6.5A2.5 2.5 0 0 0 4 5.5z"/>',
    "clock": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 3"/>',
    "info": '<circle cx="12" cy="12" r="9"/><path d="M12 8h.01M11 12h1v5h1"/>',
    "blink": '<path d="M2 12c3 4 7 6 10 6s7-2 10-6"/><path d="M5 15l-2 2M9 17l-1 3M15 17l1 3M19 15l2 2"/>',
}

# Palette tokens (see .streamlit/config.toml and assets/styles.css). Only these colours are used.
PALETTE = {
    "primary": "#344F50", "accent": "#668583", "background": "#FAF7F0", "gold": "#DCCBA8", "soft_green": "#B7C9BE",
    "white": "#FFFFFF", "amber": "#E8A23A",
    # aliases kept for older code
    "teal": "#344F50", "deep_teal": "#2A4041", "aqua": "#DCCBA8", "light_cyan": "#EEF2EC", "navy": "#2A4041",
    "soft_grey": "#FAF7F0", "purple": "#668583",
}
# Accent name -> (icon/line colour, soft background), all derived from the palette.
ACCENTS = {
    "teal": ("#344F50", "#EEF2EC"),
    "sky": ("#2A4041", "#EEF2EC"),
    "violet": ("#668583", "#E6ECE8"),
    "amber": ("#C77F12", "#FDF1DE"),
    "rose": ("#668583", "#E6ECE8"),
    "emerald": ("#2A4041", "#EEF2EC"),
    "slate": ("#2A4041", "#E9EEEA"),
    "indigo": ("#2A4041", "#E9EEEA"),
}

# Header icon name -> round badge symbol (components/art.py)
_BADGE_FOR_ICON = {"eye": "eye", "chart": "chart", "shield": "shield", "info": "question", "user": "user",
                   "book": "book", "clock": "clock", "camera": "camera", "blink": "eye", "card": "chart",
                   "drop": "eye", "dial": "eye", "grid": "eye", "contrast": "eye"}


def page_theme(name: str) -> None:
    """Choose the area palette for this page.

    home -> Champagne Grey · glass/aqua/amber/clinical -> Platinum Teal · dark -> Titanium Aqua ·
    premium -> Graphite Silver. The light/dark mode (Silver Champagne / Obsidian Pearl Elite) is applied site-wide.
    """
    from components.theme import AREA_FOR_PAGE_THEME, area_css

    st.session_state["_page_theme"] = name
    st.html(f"<style>{area_css(AREA_FOR_PAGE_THEME[name])}</style>")


def icon_svg(name: str, size: int = 26, colour: str | None = None) -> str:
    """Decorative line icon as an <img> (st.html strips inline SVG). Default colour = the page's primary."""
    from components.graphics import svg_img

    if colour is None:
        from components.theme import AREA_FOR_PAGE_THEME, colour as tok

        colour = tok("primary", AREA_FOR_PAGE_THEME.get(st.session_state.get("_page_theme", "glass"), "platinum_teal"))

    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" '
        f'stroke="{colour}" color="{colour}" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">'
        f"{ICONS[name]}</svg>"
    )
    return svg_img(svg, size, size, "")


def _css() -> str:
    return (ASSETS_DIR / "styles.css").read_text(encoding="utf-8")


def inject_css() -> None:
    from components.theme import area_css, mode_css

    st.html(f"<style>{_css()}{mode_css()}{area_css('platinum_teal')}</style>")


def page_header(title: str, subtitle: str, icon: str = "eye", accent: str = "teal", variant: str = "",
                art: str | None = None) -> None:
    """Page title block: title and subtitle on the left, a round badge or test illustration on the right.

    ``art``: "badge:<kind>" or "test:<kind>" (see components/art.py). Defaults to a badge chosen from ``icon``.
    ``variant``: '' (light), 'clinic', 'amber' or 'dark'.
    """
    from components import art as artlib

    if not variant:
        variant = {"amber": "amber"}.get(st.session_state.get("_page_theme", "glass"), "")
    art = art or f"badge:{_BADGE_FOR_ICON.get(icon, 'eye')}"
    kind, name = art.split(":", 1)
    from components.theme import AREA_FOR_PAGE_THEME, AREAS

    area = AREA_FOR_PAGE_THEME.get(st.session_state.get("_page_theme", "glass"), "platinum_teal")
    fill = AREAS[area]["light"]["primary2"]  # dark badge in both modes so the white symbol stays readable
    pic = artlib.badge(name, 104, fill) if kind == "badge" else artlib.test_art(name, 116)
    st.html(
        f'<div class="en-header {variant}"><div class="txt"><h2>{html.escape(title)}</h2>'
        f"<p>{html.escape(subtitle)}</p></div><div class=\"art\">{pic}</div></div>"
    )


def test_steps(current: int, labels: tuple[str, str, str] = ("Set up", "Test", "Result")) -> None:
    """1-2-3 step indicator for test pages. ``current`` is 1, 2 or 3."""
    parts = []
    for i, label in enumerate(labels, start=1):
        cls = "on" if i == current else "done" if i < current else ""
        parts.append(f'<div class="s {cls}"><div class="n">{"✓" if i < current else i}</div><div class="l">{label}</div></div>')
        if i < len(labels):
            parts.append(f'<div class="bar {"done" if i < current else ""}"></div>')
    st.html(f'<div class="en-steps">{"".join(parts)}</div>')


def disclaimer_box() -> None:
    st.info(DISCLAIMER, title="Screening only — not a diagnosis", icon=":material/health_and_safety:")


def urgent_care_box() -> None:
    st.error(URGENT_CARE, title="When to seek urgent care", icon=":material/emergency:")


def require_disclaimer() -> None:
    """Block a test page until the user has acknowledged the disclaimer."""
    if st.session_state.get("disclaimer_ack"):
        return
    with st.container(key="glass_disclaimer_gate"):
        st.subheader("Before you start")
        disclaimer_box()
        if st.button(
            "I understand — start the test",
            type="primary",
            icon=":material/arrow_forward:",
            key="disclaimer_accept",
            width="stretch",
        ):
            st.session_state.disclaimer_ack = True
            st.rerun()
        st.caption("Screening only, not a diagnosis. Your results are saved in the clinic's patient records.")
        with st.expander("When to seek urgent care"):
            urgent_care_box()
    st.stop()


def _use_standard_size() -> None:
    from config.settings import CARD_WIDTH_MM, DEFAULT_PX_PER_MM

    st.session_state.calibration = {
        "card_width_px": CARD_WIDTH_MM * DEFAULT_PX_PER_MM,
        "px_per_mm": DEFAULT_PX_PER_MM,
        "approximate": True,
    }


def require_calibration(return_page: str | None = None) -> dict:
    """Return the calibration, or offer to calibrate / use an approximate standard size."""
    cal = st.session_state.get("calibration")
    if cal:
        if cal.get("approximate"):
            st.warning(
                "Using an approximate standard screen size, so sizes (and results) may be off by several lines. "
                "Calibrate with a bank card for accurate results.",
                icon=":material/straighten:",
            )
        return cal
    with st.container(key="glass_calibration_gate"):
        st.subheader("Calibrate your screen first")
        st.markdown(
            "This test draws letters and grids at exact physical sizes, so EyeNova needs to know your screen size. "
            "It takes about 30 seconds with any bank card."
        )
        c1, c2 = st.columns(2)
        if c1.button("Calibrate now (recommended)", type="primary", icon=":material/credit_card:", width="stretch",
                     key="cal_gate_go"):
            st.session_state.cal_return = return_page
            st.switch_page("app_pages/calibration.py")
        c2.button("Skip — use a standard size", icon=":material/fast_forward:", width="stretch",
                  on_click=_use_standard_size, key="cal_gate_skip")
    st.stop()


def steps(items: list[str]) -> None:
    """Numbered instruction list."""
    st.markdown("\n".join(f"{i}. {text}" for i, text in enumerate(items, 1)))


def level_badge(level: str) -> str:
    text = {"ok": "No concern flagged", "attention": "Worth checking", "prompt": "See a professional", "info": "Info"}[level]
    return f'<span class="en-badge {level}">{text}</span>'


def topbar() -> None:
    """Slim safety strip plus account status and the prominent Start Eye Test button."""
    user = st.session_state.get("user")
    with st.container(horizontal=True, vertical_alignment="center", key="topstrip"):
        st.html(
            '<div class="en-topbar"><span><b>Emergency?</b> Sudden vision loss, new flashes or floaters, or a painful '
            "red eye — seek urgent care now.</span></div>"
        )
        if user:
            st.caption(f"Signed in as **{user['display_name']}**")
            if st.button("Log out", icon=":material/logout:", key="top_logout"):
                st.session_state.user = None
                st.rerun()
        if st.button("Start Eye Test", type="primary", icon=":material/visibility:", key="top_start"):
            st.switch_page("app_pages/instructions.py")


def footer() -> None:
    """Dark gradient footer with real navigation links."""
    year = __import__("datetime").date.today().year
    with st.container(key="enfooter"):
        c1, c2, c3, c4 = st.columns([1.4, 1, 1, 1])
        with c1:
            st.html('<div class="en-footer-brand">EyeNova <span>AI</span></div>'
                    '<div class="en-footer-tag">Smart Eye Care. Powered by AI.</div>'
                    '<p class="en-footer-p">Preliminary eye screening with calibrated clinical methods and '
                    "laboratory-style reports.</p>")
        with c2:
            st.markdown("**Eye tests**")
            st.page_link("app_pages/visual_acuity.py", label="Visual acuity")
            st.page_link("app_pages/colour_vision.py", label="Colour vision")
            st.page_link("app_pages/amsler.py", label="Amsler grid")
            st.page_link("app_pages/astigmatism.py", label="Astigmatism")
        with c3:
            st.markdown("**EyeNova AI**")
            st.page_link("app_pages/home.py", label="Home")
            st.page_link("app_pages/about.py", label="About")
            st.page_link("app_pages/results.py", label="Results")
            st.page_link("app_pages/contact.py", label="Contact")
        with c4:
            st.markdown("**Safety**")
            st.page_link("app_pages/privacy.py", label="Privacy policy")
            st.page_link("app_pages/disclaimer.py", label="Safety & disclaimer")
            st.page_link("app_pages/faq.py", label="FAQ")
        st.html(f'<div class="en-footer-bottom">© {year} EyeNova AI · preliminary screening only · not a substitute '
                "for an eye examination by an optometrist or ophthalmologist.</div>")


def eye_cover_instruction(eye: str) -> None:
    if eye == "both":
        st.info("Keep **both eyes open** and uncovered. You are testing your binocular (both-eyes) vision.",
                icon=":material/visibility:")
        return
    other = "left" if eye == "right" else "right"
    st.info(
        f"Cover your **{other}** eye with your palm (don't press on it). Keep both eyes open behind your hand. "
        f"You are now testing your **{eye}** eye.",
        icon=":material/visibility:",
    )


def nav_button(page: str, label: str, icon: str = ":material/arrow_forward:", primary: bool = True) -> None:
    """A real button that opens another page (clearer than a text link)."""
    key = "nav_" + "".join(ch if ch.isalnum() else "_" for ch in page + label)
    if st.button(label, icon=icon, type="primary" if primary else "secondary", key=key):
        st.switch_page(page)
