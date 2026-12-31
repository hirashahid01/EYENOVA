"""SVG/HTML builders for test stimuli.

All stimuli are drawn in CSS pixels sized from the user's calibration, so a
millimetre on screen is a real millimetre (within the calibration error).

``st.html`` sanitises inline ``<svg>`` markup, so every SVG is embedded as an
``<img>`` with a base64 data URI. The ``width``/``height`` attributes are CSS
pixels, which keeps the physical size exact.
"""

from __future__ import annotations

import base64
import html
import math

from config.settings import CARD_HEIGHT_MM, CARD_WIDTH_MM
from models.visual_acuity import ROTATION_DEG

TUMBLING_E_PATH = "M0 0H5V1H1V2H5V3H1V4H5V5H0Z"  # 5x5 grid, opening to the right
SVG_NS = 'xmlns="http://www.w3.org/2000/svg"'


def svg_img(svg: str, width: float, height: float, alt: str, css_class: str = "") -> str:
    """Embed SVG markup as an <img> of exact CSS-pixel size."""
    data = base64.b64encode(svg.encode("utf-8")).decode("ascii")
    cls = f' class="{css_class}"' if css_class else ""
    return (
        f'<img{cls} src="data:image/svg+xml;base64,{data}" width="{width:.3f}" height="{height:.3f}" '
        f'alt="{html.escape(alt)}" style="width:{width:.3f}px;height:{height:.3f}px;max-width:none;display:block"/>'
    )


def tumbling_e(direction: str, height_px: float, colour: str = "#000") -> str:
    """A Tumbling E whose bars and gaps are each 1/5 of its height."""
    rot = ROTATION_DEG[direction]
    svg = (
        f'<svg {SVG_NS} width="{height_px:.3f}" height="{height_px:.3f}" viewBox="0 0 5 5" shape-rendering="crispEdges">'
        f'<path d="{TUMBLING_E_PATH}" fill="{colour}" transform="rotate({rot} 2.5 2.5)"/></svg>'
    )
    return f'<div class="eyenova-stimulus">{svg_img(svg, height_px, height_px, "Tumbling E optotype")}</div>'


def bank_card(width_px: float) -> str:
    """Rectangle with ID-1 proportions for calibration."""
    h = width_px * CARD_HEIGHT_MM / CARD_WIDTH_MM
    radius = width_px * 3.18 / CARD_WIDTH_MM
    return (
        '<div class="eyenova-card-wrap">'
        f'<div class="eyenova-card" style="width:{width_px:.2f}px;height:{h:.2f}px;border-radius:{radius:.2f}px">'
        '<div class="chip"></div><span>Place your card here</span></div></div>'
    )


def ruler(px_per_mm: float, length_mm: int = 100) -> str:
    """A millimetre ruler to sanity-check calibration with a physical ruler."""
    w = length_mm * px_per_mm + 2
    ticks = []
    for mm in range(length_mm + 1):
        x = mm * px_per_mm + 1
        tick_h = 18 if mm % 10 == 0 else 11 if mm % 5 == 0 else 6
        ticks.append(f'<line x1="{x:.2f}" y1="0" x2="{x:.2f}" y2="{tick_h}" stroke="#0f2a2e" stroke-width="1"/>')
        if mm % 10 == 0:
            ticks.append(
                f'<text x="{x:.2f}" y="32" font-size="11" font-family="Arial" text-anchor="middle" '
                f'fill="#0f2a2e">{mm // 10}</text>'
            )
    svg = f'<svg {SVG_NS} width="{w:.2f}" height="36">{"".join(ticks)}</svg>'
    return (
        f'<div class="eyenova-ruler">{svg_img(svg, w, 36, f"{length_mm} millimetre ruler")}'
        '<div class="caption">cm</div></div>'
    )


def amsler_grid(square_px: float, squares: int = 20) -> str:
    size = square_px * squares
    lines = []
    for i in range(squares + 1):
        p = i * square_px + 1
        lines.append(f'<line x1="{p:.2f}" y1="1" x2="{p:.2f}" y2="{size + 1:.2f}"/>')
        lines.append(f'<line x1="1" y1="{p:.2f}" x2="{size + 1:.2f}" y2="{p:.2f}"/>')
    c = size / 2 + 1
    dot = max(square_px * 0.35, 3)
    full = size + 2
    svg = (
        f'<svg {SVG_NS} width="{full:.2f}" height="{full:.2f}">'
        f'<rect width="{full:.2f}" height="{full:.2f}" fill="#fff"/>'
        f'<g stroke="#111" stroke-width="1.2" shape-rendering="crispEdges">{"".join(lines)}</g>'
        f'<circle cx="{c:.2f}" cy="{c:.2f}" r="{dot:.2f}" fill="#111"/></svg>'
    )
    return f'<div class="eyenova-stimulus amsler">{svg_img(svg, full, full, "Amsler grid with a central dot")}</div>'


def clock_dial(diameter_px: float) -> str:
    """Clock-dial astigmatism chart: 12 bundles of 3 parallel lines."""
    r = diameter_px / 2
    c = r + 4
    inner, outer = r * 0.16, r * 0.80
    gap = max(diameter_px * 0.012, 2.5)
    stroke = max(diameter_px * 0.0075, 1.6)
    parts = []
    labels = []
    for hour in range(1, 13):
        ang = math.radians(hour * 30 - 90)  # 12 o'clock points up
        dx, dy = math.cos(ang), math.sin(ang)
        px, py = -dy, dx  # perpendicular
        for k in (-1, 0, 1):
            ox, oy = px * gap * k, py * gap * k
            parts.append(
                f'<line x1="{c + dx * inner + ox:.2f}" y1="{c + dy * inner + oy:.2f}" '
                f'x2="{c + dx * outer + ox:.2f}" y2="{c + dy * outer + oy:.2f}"/>'
            )
        lx, ly = c + dx * r * 0.92, c + dy * r * 0.92
        labels.append(
            f'<text x="{lx:.2f}" y="{ly:.2f}" fill="#0f2a2e" font-family="Arial" font-size="{max(r * 0.09, 11):.1f}" '
            f'font-weight="700" text-anchor="middle" dominant-baseline="central">{hour}</text>'
        )
    size = diameter_px + 8
    svg = (
        f'<svg {SVG_NS} width="{size:.2f}" height="{size:.2f}">'
        f'<rect width="{size:.2f}" height="{size:.2f}" fill="#fff"/>'
        f'<g stroke="#000" stroke-width="{stroke:.2f}" stroke-linecap="butt">{"".join(parts)}</g>'
        f'{"".join(labels)}'
        f'<circle cx="{c:.2f}" cy="{c:.2f}" r="{max(r * 0.03, 3):.2f}" fill="#0d9488"/></svg>'
    )
    return f'<div class="eyenova-stimulus">{svg_img(svg, size, size, "Clock dial chart with 12 numbered line groups")}</div>'


# Arial/Helvetica bold capital height is ~0.716 em.
CAP_HEIGHT_EM = 0.716


def contrast_letter(letter: str, grey: int, height_px: float) -> str:
    font_px = height_px / CAP_HEIGHT_EM
    box = height_px * 2.2
    # The grey level IS the stimulus. "!important" is required: styles.css forces black text on test screens.
    return (
        f'<div class="eyenova-stimulus contrast" style="background:#ffffff;width:{box:.1f}px;height:{box:.1f}px" '
        f'role="img" aria-label="Contrast test letter">'
        f'<span style="color:rgb({grey},{grey},{grey}) !important;font:700 {font_px:.2f}px Arial,Helvetica,sans-serif;'
        f'line-height:1">{letter}</span></div>'
    )


def _e_group(direction: str, x: float, y: float, h: float) -> str:
    rot = ROTATION_DEG[direction]
    s = h / 5
    return (f'<g transform="translate({x:.3f} {y:.3f}) scale({s:.5f})">'
            f'<path d="{TUMBLING_E_PATH}" fill="#000" transform="rotate({rot} 2.5 2.5)"/></g>')


def etdrs_line(directions: list[str], height_px: float, current: int, max_width_px: float = 680) -> str:
    """A crowded chart line, as on an ETDRS chart.

    Optotypes are separated by one optotype width (ETDRS spacing). A teal marker
    under the optotype to identify is placed one optotype height below the line,
    outside the crowding zone. When the line is too wide for the screen, a single
    optotype surrounded by crowding bars is shown instead (same crowding effect).
    """
    h = height_px
    n = len(directions)
    width = n * h + (n - 1) * h
    marker_h = max(h * 0.35, 8)
    if width <= max_width_px:
        pad = 4
        total_w, total_h = width + 2 * pad, h + h * 0.6 + marker_h + 2 * pad
        parts = [_e_group(d, pad + i * 2 * h, pad, h) for i, d in enumerate(directions)]
        cx = pad + current * 2 * h + h / 2
        my = pad + h + h * 0.6
        parts.append(f'<path d="M{cx - marker_h:.2f} {my + marker_h:.2f} L{cx:.2f} {my:.2f} '
                     f'L{cx + marker_h:.2f} {my + marker_h:.2f} Z" fill="#0d9488"/>')
        svg = (f'<svg {SVG_NS} width="{total_w:.2f}" height="{total_h:.2f}" shape-rendering="crispEdges">'
               f'<rect width="100%" height="100%" fill="#fff"/>{"".join(parts)}</svg>')
        alt = f"Chart line of {n} Tumbling E optotypes; identify number {current + 1}"
        return f'<div class="eyenova-stimulus">{svg_img(svg, total_w, total_h, alt)}</div>'
    # Crowded single optotype: bars at 0.5 optotype spacing, bar thickness = stroke width.
    stroke = h / 5
    gap = h / 2
    size = h + 2 * (gap + stroke) + 8
    o = 4 + gap + stroke
    bars = [
        (o, 4, h, stroke), (o, o + h + gap, h, stroke),          # top, bottom
        (4, o, stroke, h), (o + h + gap, o, stroke, h),          # left, right
    ]
    rects = "".join(f'<rect x="{x:.2f}" y="{y:.2f}" width="{w:.2f}" height="{hh:.2f}" fill="#000"/>' for x, y, w, hh in bars)
    svg = (f'<svg {SVG_NS} width="{size:.2f}" height="{size:.2f}" shape-rendering="crispEdges">'
           f'<rect width="100%" height="100%" fill="#fff"/>{rects}{_e_group(directions[current], o, o, h)}</svg>')
    return f'<div class="eyenova-stimulus">{svg_img(svg, size, size, "Tumbling E surrounded by crowding bars")}</div>'
