"""Procedural pseudoisochromatic plate generator (original EyeNova artwork).

Real Ishihara plates are copyrighted and their printed colours cannot be
reproduced faithfully on an uncalibrated screen, so EyeNova AI generates its
own plates from first principles instead:

1. Colours are chosen on *dichromatic confusion lines*. We use the
   physiologically based dichromacy simulation matrices of Machado, Oliveira &
   Fernandes (IEEE TVCG 2009, severity 1.0), which act on linear RGB. For
   protanopia and deuteranopia the matrix has rank 2, so its null-space vector
   ``v`` satisfies ``M @ v = 0``: colours ``B + a*v`` (figure) and ``B - a*v``
   (background) look identical to a simulated dichromat but differ clearly for
   a trichromat. Tritan plates use the direction of the smallest singular value.
2. Every dot gets a random brightness factor applied in linear light.
   Because the simulation is linear, ``M @ (k*c) = k * (M @ c)``, so the
   brightness noise is identical for figure and background and cannot be used
   as a luminance cue.
3. Dots of several sizes are packed into a circle with OpenCV; a dot belongs
   to the figure when its centre falls inside the rendered numeral.

These plates are *Ishihara-style*, not Ishihara plates, and are not clinically
validated. Screen colour gamut, white point and brightness all change the
colours that reach the eye.
"""

from __future__ import annotations

import cv2
import numpy as np

MACHADO = {
    "protan": np.array(
        [[0.152286, 1.052583, -0.204868], [0.114503, 0.786281, 0.099216], [-0.003882, -0.048116, 1.051998]]
    ),
    "deutan": np.array(
        [[0.367322, 0.860646, -0.227968], [0.280085, 0.672501, 0.047413], [-0.011820, 0.042940, 0.968881]]
    ),
    "tritan": np.array(
        [[1.255528, -0.076749, -0.178779], [-0.078411, 0.930809, 0.147602], [0.004733, 0.691367, 0.303900]]
    ),
}

# Centre colours (sRGB) chosen to look like a typical plate palette.
BASE_SRGB = {
    "protan": (168, 150, 104),
    "deutan": (168, 150, 104),
    "tritan": (150, 160, 150),
    "control": (205, 160, 110),
}

K_MIN, K_MAX = 0.72, 1.12  # per-dot brightness jitter (linear light)
LIN_LO, LIN_HI = 0.015, 0.985


def srgb_to_linear(rgb: np.ndarray) -> np.ndarray:
    c = np.asarray(rgb, dtype=float) / 255.0
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def linear_to_srgb(lin: np.ndarray) -> np.ndarray:
    c = np.clip(np.asarray(lin, dtype=float), 0.0, 1.0)
    s = np.where(c <= 0.0031308, 12.92 * c, 1.055 * np.power(c, 1 / 2.4) - 0.055)
    return np.clip(np.round(s * 255.0), 0, 255).astype(np.uint8)


def confusion_vector(kind: str) -> np.ndarray:
    """Unit direction in linear RGB that the simulated dichromat cannot see."""
    _, _, vt = np.linalg.svd(MACHADO[kind])
    v = vt[-1]
    # Sign convention: make the red channel component positive (figure warmer).
    if v[0] < 0:
        v = -v
    return v / np.linalg.norm(v)


def _max_amplitude(base: np.ndarray, v: np.ndarray) -> float:
    """Largest a so that k*(base ± a v) stays in gamut for all k in [K_MIN, K_MAX]."""
    lo, hi = LIN_LO / K_MIN, LIN_HI / K_MAX
    best = np.inf
    for sign in (1.0, -1.0):
        for c in range(3):
            d = sign * v[c]
            if abs(d) < 1e-9:
                if not (lo <= base[c] <= hi):
                    return 0.0
                continue
            limit = (hi - base[c]) / d if d > 0 else (lo - base[c]) / d
            best = min(best, limit)
    return max(float(best), 0.0)


def plate_colours(kind: str) -> tuple[np.ndarray, np.ndarray]:
    """Return (figure, background) colours in linear RGB for a plate type."""
    base = srgb_to_linear(BASE_SRGB["control" if kind == "control" else kind])
    if kind == "control":
        # Visible to everyone: a large luminance difference, same hue.
        return base * 0.22, base
    v = confusion_vector(kind)
    a = 0.95 * _max_amplitude(base, v)
    return base + a * v, base - a * v


def simulated_difference(kind: str, sim_kind: str | None = None) -> tuple[float, float]:
    """(normal, simulated) Euclidean distance between figure and background.

    Used by the tests to prove the plate hides its figure from the simulated
    dichromat while showing it to a trichromat.
    """
    fig, bg = plate_colours(kind)
    m = MACHADO[sim_kind or kind]
    return float(np.linalg.norm(fig - bg)), float(np.linalg.norm(m @ fig - m @ bg))


def _numeral_mask(text: str, size: int) -> np.ndarray:
    mask = np.zeros((size, size), np.uint8)
    font = cv2.FONT_HERSHEY_DUPLEX
    thickness = max(int(size * 0.085), 6)
    target_w = size * (0.40 if len(text) == 1 else 0.66)
    (w, h), _ = cv2.getTextSize(text, font, 1.0, thickness)
    scale = target_w / max(w, 1)
    (w, h), _ = cv2.getTextSize(text, font, scale, thickness)
    org = (int((size - w) / 2), int((size + h) / 2))
    cv2.putText(mask, text, org, font, scale, 255, thickness, cv2.LINE_AA)
    mask = cv2.dilate(mask, np.ones((5, 5), np.uint8), iterations=1)
    return mask > 127


def generate_plate(text: str, kind: str, seed: int, size: int = 440) -> np.ndarray:
    """Render a plate as an RGB uint8 image (``size`` x ``size``)."""
    rng = np.random.default_rng(seed)
    fig_lin, bg_lin = plate_colours(kind)
    v = None if kind == "control" else confusion_vector(kind)

    img = np.full((size, size, 3), 255, np.uint8)
    centre = size / 2.0
    radius = size * 0.47
    mask = _numeral_mask(text, size) if text else np.zeros((size, size), bool)

    scale = size / 440.0
    radii = np.array([3.5, 4.5, 5.5, 7.0, 8.5, 10.5]) * scale
    weights = np.array([0.24, 0.22, 0.2, 0.16, 0.11, 0.07])
    gap = 1.2 * scale
    cell = 2 * radii.max() + gap
    grid: dict[tuple[int, int], list[tuple[float, float, float]]] = {}

    # Largest dots first gives tighter packing.
    attempts = 26000
    r_choice = np.sort(rng.choice(radii, size=attempts, p=weights))[::-1]
    ang = rng.uniform(0, 2 * np.pi, attempts)
    rad = radius * np.sqrt(rng.uniform(0, 1, attempts))
    jitter = rng.uniform(K_MIN, K_MAX, attempts)
    shade = rng.uniform(0.55, 1.0, attempts)

    for i in range(attempts):
        r = r_choice[i]
        x = centre + rad[i] * np.cos(ang[i])
        y = centre + rad[i] * np.sin(ang[i])
        if np.hypot(x - centre, y - centre) + r > radius:
            continue
        gx, gy = int(x // cell), int(y // cell)
        clash = False
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for ox, oy, orr in grid.get((gx + dx, gy + dy), ()):
                    if (ox - x) ** 2 + (oy - y) ** 2 < (orr + r + gap) ** 2:
                        clash = True
                        break
                if clash:
                    break
            if clash:
                break
        if clash:
            continue
        grid.setdefault((gx, gy), []).append((x, y, r))

        is_fig = bool(mask[min(int(y), size - 1), min(int(x), size - 1)])
        if v is None:
            colour = fig_lin if is_fig else bg_lin
        else:
            mid = (fig_lin + bg_lin) / 2.0
            amp = (fig_lin - bg_lin) / 2.0
            # shade varies how far along the confusion line each dot sits.
            colour = mid + (amp * shade[i] if is_fig else -amp * shade[i])
        srgb = linear_to_srgb(colour * jitter[i])
        cv2.circle(
            img,
            (int(round(x * 4)), int(round(y * 4))),
            int(round(r * 4)),
            tuple(int(c) for c in srgb),
            thickness=-1,
            lineType=cv2.LINE_AA,
            shift=2,
        )
    return img
