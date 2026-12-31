"""Decorative EyeNova illustrations (SVG) in the brand palette.

These are decoration only — they are never used as test stimuli. Real test
stimuli live in components/graphics.py and keep their clinical colours.
"""

from __future__ import annotations

from components.graphics import svg_img

DEEP = "#344F50"
MUTED = "#668583"
IVORY = "#FAF7F0"
GOLD = "#DCCBA8"
SAGE = "#B7C9BE"
NAVY = "#263747"

NS = 'xmlns="http://www.w3.org/2000/svg"'


def _img(svg: str, w: float, h: float, alt: str = "", cls: str = "") -> str:
    return svg_img(svg, w, h, alt, cls)


def hero_eye(size: int = 340) -> str:
    """Large stylised eye with iris detail and golden scanning rings."""
    spokes = "".join(
        f'<line x1="200" y1="200" x2="{200 + 46 * __import__("math").cos(a * 0.2618):.1f}" '
        f'y2="{200 + 46 * __import__("math").sin(a * 0.2618):.1f}" stroke="#DDE7E1" stroke-width="1.4" opacity=".55"/>'
        for a in range(24)
    )
    ticks = "".join(
        f'<line x1="200" y1="22" x2="200" y2="{30 if i % 3 else 36}" stroke="{GOLD}" stroke-width="2" '
        f'transform="rotate({i * 10} 200 200)"/>'
        for i in range(36)
    )
    svg = f"""<svg {NS} width="400" height="400" viewBox="0 0 400 400">
<defs>
 <radialGradient id="iris" cx="50%" cy="50%" r="50%">
  <stop offset="0" stop-color="#1C2A2B"/><stop offset=".22" stop-color="#1C2A2B"/>
  <stop offset=".25" stop-color="#4F7C79"/><stop offset=".62" stop-color="#7FA8A2"/>
  <stop offset=".9" stop-color="{DEEP}"/><stop offset="1" stop-color="#22383A"/>
 </radialGradient>
 <radialGradient id="glow" cx="50%" cy="50%" r="50%">
  <stop offset="0" stop-color="#FFFFFF" stop-opacity=".95"/><stop offset="1" stop-color="{IVORY}" stop-opacity="0"/>
 </radialGradient>
 <linearGradient id="lid" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{MUTED}"/><stop offset="1" stop-color="{DEEP}"/></linearGradient>
</defs>
<circle cx="200" cy="200" r="190" fill="url(#glow)"/>
<circle cx="200" cy="200" r="178" fill="none" stroke="{GOLD}" stroke-width="1.5" opacity=".8"/>
<circle cx="200" cy="200" r="150" fill="none" stroke="{SAGE}" stroke-width="1" stroke-dasharray="3 7"/>
{ticks}
<path d="M40 200 C 95 112, 305 112, 360 200 C 305 288, 95 288, 40 200 Z" fill="#FFFFFF" stroke="url(#lid)" stroke-width="7" stroke-linejoin="round"/>
<circle cx="200" cy="200" r="74" fill="url(#iris)"/>
{spokes}
<circle cx="200" cy="200" r="27" fill="#141E1F"/>
<circle cx="222" cy="178" r="11" fill="#FFFFFF" opacity=".92"/>
<circle cx="182" cy="220" r="4.5" fill="#FFFFFF" opacity=".6"/>
<path d="M120 112 C 160 96, 240 96, 280 112" fill="none" stroke="{GOLD}" stroke-width="2.5" stroke-linecap="round" opacity=".9"/>
<circle cx="200" cy="200" r="110" fill="none" stroke="{GOLD}" stroke-width="1.2" opacity=".55"/>
</svg>"""
    return _img(svg, size, size, "EyeNova eye illustration", "en-hero-eye")


def badge(kind: str, size: int = 112, fill: str = DEEP) -> str:
    """Round deep-teal badge with a white symbol (page headers)."""
    sym = {
        "check": '<path d="M38 62 L54 78 L84 44" fill="none" stroke="#fff" stroke-width="10" stroke-linecap="round" stroke-linejoin="round"/>',
        "question": '<path d="M46 46 a16 16 0 1 1 22 15 c-6 3 -8 7 -8 13" fill="none" stroke="#fff" stroke-width="10" stroke-linecap="round"/><circle cx="60" cy="88" r="6" fill="#fff"/>',
        "lock": '<rect x="38" y="56" width="44" height="34" rx="7" fill="#fff"/><path d="M47 56 V46 a13 13 0 0 1 26 0 V56" fill="none" stroke="#fff" stroke-width="8"/><circle cx="60" cy="72" r="5" fill="#2B2F33"/>',
        "shield": '<path d="M60 28 L86 38 V58 C86 76 74 88 60 94 C46 88 34 76 34 58 V38 Z" fill="none" stroke="#fff" stroke-width="7" stroke-linejoin="round"/><path d="M44 60 s7-10 16-10 16 10 16 10 -7 10-16 10 -16-10-16-10z" fill="#fff"/><circle cx="60" cy="60" r="4.5" fill="#2B2F33"/>',
        "eye": '<path d="M28 60 s14-20 32-20 32 20 32 20 -14 20-32 20 -32-20-32-20z" fill="none" stroke="#fff" stroke-width="7" stroke-linejoin="round"/><circle cx="60" cy="60" r="9" fill="#fff"/>',
        "chart": '<path d="M34 84 H88" stroke="#fff" stroke-width="7" stroke-linecap="round"/><path d="M42 76 V60 M58 76 V44 M74 76 V52" stroke="#fff" stroke-width="9" stroke-linecap="round"/>',
        "mail": '<rect x="32" y="40" width="56" height="40" rx="6" fill="none" stroke="#fff" stroke-width="7"/><path d="M34 44 L60 64 L86 44" fill="none" stroke="#fff" stroke-width="7" stroke-linejoin="round"/>',
        "user": '<circle cx="60" cy="48" r="13" fill="none" stroke="#fff" stroke-width="7"/><path d="M36 88 a24 24 0 0 1 48 0" fill="none" stroke="#fff" stroke-width="7" stroke-linecap="round"/>',
        "book": '<path d="M36 40 h20 a8 8 0 0 1 4 2 a8 8 0 0 1 4-2 h20 v42 h-20 a8 8 0 0 0-4 2 a8 8 0 0 0-4-2 h-20 z" fill="none" stroke="#fff" stroke-width="6" stroke-linejoin="round"/>',
        "clock": '<circle cx="60" cy="60" r="27" fill="none" stroke="#fff" stroke-width="7"/><path d="M60 46 V60 L70 68" fill="none" stroke="#fff" stroke-width="7" stroke-linecap="round"/>',
        "folder": '<path d="M32 46 h20 l6 6 h30 v32 h-56 z" fill="none" stroke="#fff" stroke-width="7" stroke-linejoin="round"/>',
        "camera": '<rect x="30" y="44" width="42" height="34" rx="6" fill="none" stroke="#fff" stroke-width="7"/><path d="M74 56 L90 46 V76 L74 66" fill="none" stroke="#fff" stroke-width="7" stroke-linejoin="round"/>',
    }[kind]
    svg = (f'<svg {NS} width="120" height="120" viewBox="0 0 120 120">'
           f'<circle cx="60" cy="60" r="58" fill="{GOLD}" opacity=".45"/>'
           f'<circle cx="60" cy="60" r="50" fill="{fill}"/>'
           f'<circle cx="60" cy="60" r="50" fill="none" stroke="#FFFFFF" stroke-opacity=".18" stroke-width="2"/>{sym}</svg>')
    return _img(svg, size, size, "")


def test_art(kind: str, size: int = 120) -> str:
    """Small illustrations for test cards and test page headers (decorative, not stimuli)."""
    import math

    if kind == "acuity":
        rows = [("E", 34, 30), ("F P", 20, 56), ("T O Z", 15, 78), ("L P E D", 12, 96)]
        txt = "".join(f'<text x="60" y="{y}" text-anchor="middle" font-family="Arial" font-weight="700" '
                      f'font-size="{s}" letter-spacing="3" fill="{NAVY}">{t}</text>' for t, s, y in rows)
        body = f'<rect x="10" y="4" width="100" height="108" rx="12" fill="#fff" stroke="#E8DFCE"/>{txt}'
    elif kind == "colour":
        cols = ["#E6574F", "#F08A3E", "#F2C14E", "#A9C65A", "#4FB07A", "#3FA7A5", "#3F82C4", "#6A62C9", "#A25BB8", "#D2569A"]
        segs = ""
        for i, c in enumerate(cols):
            a0, a1 = 2 * math.pi * i / len(cols), 2 * math.pi * (i + 1) / len(cols)
            x0, y0, x1, y1 = 60 + 50 * math.cos(a0), 60 + 50 * math.sin(a0), 60 + 50 * math.cos(a1), 60 + 50 * math.sin(a1)
            segs += f'<path d="M60 60 L{x0:.1f} {y0:.1f} A50 50 0 0 1 {x1:.1f} {y1:.1f} Z" fill="{c}"/>'
        body = f'{segs}<circle cx="60" cy="60" r="17" fill="{DEEP}"/><circle cx="60" cy="60" r="50" fill="none" stroke="#fff" stroke-width="2"/>'
    elif kind == "grid":
        lines = "".join(f'<line x1="{14 + i * 9.2:.1f}" y1="14" x2="{14 + i * 9.2:.1f}" y2="106" stroke="#4A5656" stroke-width=".9"/>'
                        f'<line x1="14" y1="{14 + i * 9.2:.1f}" x2="106" y2="{14 + i * 9.2:.1f}" stroke="#4A5656" stroke-width=".9"/>'
                        for i in range(11))
        body = f'<rect x="8" y="8" width="104" height="104" rx="10" fill="#fff" stroke="#E8DFCE"/>{lines}<circle cx="60" cy="60" r="3.6" fill="#141E1F"/>'
    elif kind == "fan":
        spokes = "".join(f'<line x1="{60 + 8 * math.cos(math.radians(a)):.1f}" y1="{60 + 8 * math.sin(math.radians(a)):.1f}" '
                         f'x2="{60 + 52 * math.cos(math.radians(a)):.1f}" y2="{60 + 52 * math.sin(math.radians(a)):.1f}" '
                         f'stroke="#1E2A2B" stroke-width="1.6"/>' for a in range(0, 360, 10))
        body = spokes
    elif kind == "reading":
        lines = "".join(f'<rect x="20" y="{22 + i * 13}" width="{80 - i * 6}" height="{6 - i * .6:.1f}" rx="2" fill="{NAVY}" opacity=".85"/>' for i in range(7))
        body = f'<rect x="10" y="8" width="100" height="104" rx="12" fill="#fff" stroke="#E8DFCE"/>{lines}'
    elif kind == "contrast":
        letters = "".join(f'<text x="{24 + i * 24}" y="72" font-family="Arial" font-weight="700" font-size="30" '
                          f'text-anchor="middle" fill="rgb({g},{g},{g})">{ch}</text>'
                          for i, (ch, g) in enumerate(zip("HSZV", (30, 110, 170, 215))))
        body = f'<rect x="6" y="20" width="108" height="80" rx="12" fill="#fff" stroke="#E8DFCE"/>{letters}'
    elif kind == "calibration":
        body = (f'<rect x="14" y="30" width="92" height="58" rx="8" fill="{DEEP}"/><rect x="26" y="46" width="16" height="12" rx="2" fill="{GOLD}"/>'
                f'<path d="M14 100 H106" stroke="{MUTED}" stroke-width="3"/>'
                + "".join(f'<path d="M{14 + i * 9.2:.1f} 100 V{94 if i % 5 else 90}" stroke="{MUTED}" stroke-width="2"/>' for i in range(11)))
    elif kind == "glasses":
        body = (f'<circle cx="33" cy="64" r="21" fill="#fff" stroke="#7FA8A2" stroke-width="6"/>'
                f'<circle cx="87" cy="64" r="21" fill="#fff" stroke="#7FA8A2" stroke-width="6"/>'
                f'<path d="M54 60 q6-7 12 0 M12 60 L6 42 M108 60 L114 42" fill="none" stroke="#7FA8A2" stroke-width="6" stroke-linecap="round"/>'
                f'<path d="M25 64 h16 M79 64 h16" stroke="{GOLD}" stroke-width="5" stroke-linecap="round"/>')
    elif kind == "camera":
        body = (f'<circle cx="60" cy="60" r="48" fill="none" stroke="{GOLD}" stroke-width="2" stroke-dasharray="4 6"/>'
                f'<path d="M22 60 s16-22 38-22 38 22 38 22 -16 22-38 22 -38-22-38-22z" fill="#fff" stroke="{DEEP}" stroke-width="4"/>'
                f'<circle cx="60" cy="60" r="12" fill="{MUTED}"/><circle cx="60" cy="60" r="5" fill="#141E1F"/>')
    else:
        raise ValueError(kind)
    svg = f'<svg {NS} width="120" height="120" viewBox="0 0 120 120">{body}</svg>'
    return _img(svg, size, size, "")


def eye_zero(size: int = 120) -> str:
    """An eye shaped like a zero, for the 404 page."""
    svg = (f'<svg {NS} width="120" height="150" viewBox="0 0 120 150">'
           f'<ellipse cx="60" cy="75" rx="50" ry="68" fill="#fff" stroke="{DEEP}" stroke-width="12"/>'
           f'<circle cx="60" cy="75" r="30" fill="{MUTED}"/><circle cx="60" cy="75" r="13" fill="#141E1F"/>'
           f'<circle cx="70" cy="64" r="6" fill="#fff"/></svg>')
    return _img(svg, size, size * 1.25, "")


def robot(size: int = 150) -> str:
    svg = (f'<svg {NS} width="130" height="150" viewBox="0 0 130 150">'
           f'<line x1="65" y1="8" x2="65" y2="24" stroke="{MUTED}" stroke-width="4" stroke-linecap="round"/>'
           f'<circle cx="65" cy="8" r="6" fill="{GOLD}"/>'
           f'<rect x="20" y="24" width="90" height="66" rx="24" fill="#fff" stroke="{MUTED}" stroke-width="4"/>'
           f'<rect x="32" y="38" width="66" height="38" rx="16" fill="{NAVY}"/>'
           f'<circle cx="50" cy="57" r="8" fill="{SAGE}"/><circle cx="80" cy="57" r="8" fill="{SAGE}"/>'
           f'<rect x="38" y="96" width="54" height="40" rx="14" fill="#fff" stroke="{MUTED}" stroke-width="4"/>'
           f'<circle cx="104" cy="120" r="16" fill="none" stroke="{DEEP}" stroke-width="5"/>'
           f'<line x1="115" y1="131" x2="126" y2="144" stroke="{DEEP}" stroke-width="6" stroke-linecap="round"/></svg>')
    return _img(svg, size, size * 150 / 130, "Friendly EyeNova robot")
