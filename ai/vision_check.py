"""OpenCV computer vision: is the testing environment good enough? (lighting, glare, sharpness, face)

Runs in Python on one still photo. The photo is analysed in memory and discarded; it is never saved.

Measurements
------------
* Brightness   mean L* (CIELAB lightness, 0-100) of the whole frame
* Contrast     RMS contrast (standard deviation of grey levels)
* Glare        share of clipped highlight pixels (V channel >= 250 in HSV)
* Evenness     brightness difference between the left and right halves (side lighting)
* Sharpness    variance of the Laplacian (blur / focus measure, Pech-Pacheco et al. 2000)
* Face         YuNet, a small pre-trained neural network from the OpenCV Zoo (MIT licence). If its file is
               missing: Viola-Jones Haar cascade (OpenCV 4.x), or on OpenCV 5 YCrCb skin-region segmentation + morphology + contour shape analysis
               (Chai & Ngan 1999). Output: number of faces, size and centring.
"""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np

YUNET = Path(__file__).resolve().parent.parent / "pretrained" / "face_detection_yunet_2023mar.onnx"
FACE_SCORE = 0.7
_CASCADE = None
if hasattr(cv2, "setLogLevel"):
    cv2.setLogLevel(2)  # errors only: OpenCV 5 prints a harmless warning for each face check


def _yunet_faces(bgr: np.ndarray) -> list[tuple[int, int, int, int]] | None:
    """Faces found by YuNet, or None when the model cannot be used."""
    if not YUNET.exists() or not hasattr(cv2, "FaceDetectorYN"):
        return None
    h, w = bgr.shape[:2]
    try:
        found = cv2.FaceDetectorYN.create(str(YUNET), "", (w, h), FACE_SCORE).detect(bgr)[1]
    except cv2.error:
        return None
    return [] if found is None else [tuple(int(v) for v in f[:4]) for f in found]


def _cascade():
    """Haar cascade if this OpenCV build ships it, else None."""
    global _CASCADE
    if _CASCADE is None:
        path = getattr(getattr(cv2, "data", None), "haarcascades", "") + "haarcascade_frontalface_default.xml"
        if hasattr(cv2, "CascadeClassifier"):
            c = cv2.CascadeClassifier(path)
            _CASCADE = c if not c.empty() else False
        else:
            _CASCADE = False
    return _CASCADE or None


def _skin_faces(bgr: np.ndarray) -> list[tuple[int, int, int, int]]:
    """Fallback face finder: skin-colour region in YCrCb space with a face-like shape."""
    h, w = bgr.shape[:2]
    ycc = cv2.cvtColor(cv2.GaussianBlur(bgr, (5, 5), 0), cv2.COLOR_BGR2YCrCb)
    mask = cv2.inRange(ycc, (40, 135, 85), (240, 172, 128))
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9))
    mask = cv2.morphologyEx(cv2.morphologyEx(mask, cv2.MORPH_OPEN, k), cv2.MORPH_CLOSE, k, iterations=2)
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    out = []
    for c in contours:
        x, y, cw, ch = cv2.boundingRect(c)
        area = cv2.contourArea(c)
        if area < 0.02 * w * h or not 0.6 <= ch / max(cw, 1) <= 1.9:
            continue
        if area / (cw * ch) < 0.45:      # faces fill most of their bounding box
            continue
        out.append((x, y, cw, ch))
    return out


def detect_faces(bgr: np.ndarray) -> tuple[list[tuple[int, int, int, int]], str]:
    faces = _yunet_faces(bgr)
    if faces is not None:
        return faces, "YuNet neural network (pre-trained)"
    grey = cv2.equalizeHist(cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY))
    w = bgr.shape[1]
    casc = _cascade()
    if casc is not None:
        f = casc.detectMultiScale(grey, scaleFactor=1.1, minNeighbors=5, minSize=(max(40, w // 10),) * 2)
        return [tuple(int(v) for v in r) for r in (f if len(f) else [])], "Haar cascade (Viola-Jones)"
    return _skin_faces(bgr), "Skin-region segmentation (YCrCb)"


def decode(image_bytes: bytes) -> np.ndarray:
    arr = np.frombuffer(image_bytes, dtype=np.uint8)
    img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError("Could not read the image.")
    return img


def cover_closed(bgr: np.ndarray) -> bool:
    """True for the flat grey picture (with a small icon) that laptops send when the privacy cover is closed."""
    small = cv2.resize(bgr, (32, 24), interpolation=cv2.INTER_AREA).astype(float)
    grey = small.mean(axis=2)
    mid = float(np.median(grey))
    return bool((small.max(axis=2) - small.min(axis=2)).mean() < 3 and mid > 25 and (np.abs(grey - mid) < 4).mean() > 0.9)


def analyse_frame(bgr: np.ndarray) -> dict:
    """Return measurements and pass/warn checks for one BGR image."""
    h, w = bgr.shape[:2]
    scale = 640 / max(h, w) if max(h, w) > 640 else 1.0
    if scale != 1.0:
        bgr = cv2.resize(bgr, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA)
        h, w = bgr.shape[:2]
    grey = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    lab = cv2.cvtColor(bgr, cv2.COLOR_BGR2LAB)
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
    brightness = float(lab[:, :, 0].mean() * 100 / 255)
    contrast = float(grey.std())
    glare = float((hsv[:, :, 2] >= 250).mean() * 100)
    left, right = grey[:, : w // 2].mean(), grey[:, w // 2:].mean()
    unevenness = float(abs(left - right) / 255 * 100)
    sharpness = float(cv2.Laplacian(grey, cv2.CV_64F).var())
    faces, detector = detect_faces(bgr)
    face = max(faces, key=lambda f: f[2] * f[3]) if faces else None
    m = {"brightness": round(brightness, 1), "contrast": round(contrast, 1), "glare_pct": round(glare, 2),
         "unevenness_pct": round(unevenness, 1), "sharpness": round(sharpness, 1), "faces": len(faces),
         "face_width_pct": round(face[2] / w * 100, 1) if face else None,
         "face_offset_pct": round(abs((face[0] + face[2] / 2) - w / 2) / w * 100, 1) if face else None,
         "face_box": face, "size": (w, h), "detector": detector}
    m["checks"] = _checks(m)
    m["ok"] = all(c["ok"] for c in m["checks"])
    return m


def _checks(m: dict) -> list[dict]:
    out = []

    def add(name, ok, good, bad):
        out.append({"check": name, "ok": bool(ok), "message": good if ok else bad})

    add("Room lighting", 35 <= m["brightness"] <= 85, "Lighting is good.",
        "Too dark — switch on a room light." if m["brightness"] < 35 else "Very bright — avoid direct sunlight.")
    add("Glare", m["glare_pct"] < 3, "No strong glare.", "Strong glare or a bright light behind you — move it away.")
    add("Even lighting", m["unevenness_pct"] < 18, "Light is even.", "Light comes from one side — face the light.")
    add("Camera focus", m["sharpness"] >= 60, "Image is sharp.", "Image is blurry — clean the camera and hold still.")
    if m["faces"] == 0:
        add("Face", False, "", "No face found — sit in front of the camera.")
    elif m["faces"] > 1:
        add("Face", False, "", "More than one face — only the person being tested should be in view.")
    else:
        add("Face", True, "One face detected.", "")
        add("Centred", m["face_offset_pct"] <= 15, "Face is centred.", "Move to the centre of the screen.")
        add("Not too close", m["face_width_pct"] <= 45, "Distance looks fine for setup.",
            "You are very close to the screen — sit back.")
    return out


def annotate(bgr: np.ndarray, m: dict) -> np.ndarray:
    """Copy of the image with the detected face box drawn (shown once, never stored)."""
    img = bgr.copy()
    w0, h0 = m["size"]
    if (img.shape[1], img.shape[0]) != (w0, h0):
        img = cv2.resize(img, (w0, h0), interpolation=cv2.INTER_AREA)
    if m["face_box"]:
        x, y, w, h = m["face_box"]
        cv2.rectangle(img, (x, y), (x + w, y + h), (115, 179, 47), 3)
    return cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
