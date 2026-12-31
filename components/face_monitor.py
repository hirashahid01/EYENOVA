"""On-device face monitoring: screen distance and blink tracking.

Runs Google MediaPipe Face Landmarker (Tasks Vision, WebAssembly) **inside the
user's browser**. Camera frames are never sent to the Streamlit server, never
uploaded and never stored; only a small numeric summary is returned to Python
when the user presses *Stop & save summary*.

Distance estimation
    The horizontal visible iris diameter of adults is close to constant
    (about 11.7 mm, SD ~0.5 mm). With a pinhole camera model,
    ``distance = focal_px * 11.7 mm / iris_px``. ``focal_px`` comes from a
    one-step calibration at a distance the user measured; without it a 60°
    horizontal field of view is assumed and the estimate is labelled rough.

Blink detection
    Eye Aspect Ratio (EAR, Soukupova & Cech, 2016) from six eyelid landmarks
    per eye. The open-eye baseline is the median EAR of the first ~2 seconds;
    a blink is a closure below ``ratio * baseline`` lasting 50-500 ms.
"""

from __future__ import annotations

from typing import Callable

import streamlit as st

VISION_VERSION = "0.10.14"

_HTML = """
<div class="fm">
  <div class="controls">
    <button id="start" type="button" class="primary">Start camera</button>
    <button id="stop" type="button" disabled>Stop &amp; save summary</button>
    <span class="cal">
      <label for="known">Measured distance (cm)</label>
      <input id="known" type="number" min="20" max="150" step="1" value="50" />
      <button id="calibrate" type="button" disabled>Calibrate at this distance</button>
    </span>
  </div>
  <div id="status" class="status" role="status" aria-live="polite">Camera is off.</div>
  <div id="warning" class="warning" role="alert" hidden></div>
  <div id="break" class="break" role="alert" hidden>
    <strong>20-20-20 break:</strong> look at something about 20 feet (6 m) away for 20 seconds.
    <button id="breakbtn" type="button">Start 20-second break</button> <span id="breakcount"></span>
  </div>
  <div class="stage">
    <video id="video" playsinline muted autoplay></video>
    <canvas id="overlay"></canvas>
  </div>
  <div class="readouts">
    <div class="tile"><div class="lbl" id="l1">Distance</div><div class="val" id="v1">–</div></div>
    <div class="tile"><div class="lbl" id="l2">Average</div><div class="val" id="v2">–</div></div>
    <div class="tile"><div class="lbl" id="l3">Time too close</div><div class="val" id="v3">–</div></div>
  </div>
  <canvas id="spark" class="spark" height="70" aria-label="Eye openness over time"></canvas>
</div>
"""

_CSS = """
.fm { font-family: var(--st-font, sans-serif); color: var(--st-text-color); }
.controls { display:flex; flex-wrap:wrap; gap:.5rem; align-items:center; margin-bottom:.6rem; }
.cal { display:flex; flex-wrap:wrap; gap:.4rem; align-items:center; }
.cal label { font-size:.85rem; }
input { width:5rem; padding:.35rem .45rem; border-radius:8px; border:1px solid rgba(52,79,80,.35);
  background: var(--st-background-color); color: var(--st-text-color); }
button { font: inherit; padding:.45rem .9rem; border-radius:10px; border:1px solid rgba(52,79,80,.35);
  background: var(--st-secondary-background-color); color: var(--st-text-color); cursor:pointer; }
button.primary { background: var(--st-primary-color); color:#fff; border-color: transparent; }
button:disabled { opacity:.5; cursor:not-allowed; }
button:focus-visible, input:focus-visible { outline: 3px solid #DCCBA8; outline-offset: 2px; }
.status { font-size:.9rem; margin:.3rem 0; }
.warning { background:#fee2e2; color:#991b1b; border-radius:12px; padding:.7rem 1rem; font-weight:700; margin:.4rem 0; }
.break { background:#e0f2fe; color:#075985; border-radius:12px; padding:.7rem 1rem; margin:.4rem 0; }
.stage { position:relative; width:100%; max-width:820px; aspect-ratio:4/3; background:#1F2F30; border-radius:16px;
  overflow:hidden; margin:.4rem 0; }
video, #overlay { position:absolute; inset:0; width:100%; height:100%; object-fit:cover; transform:scaleX(-1); }
.readouts { display:grid; grid-template-columns:repeat(auto-fit,minmax(140px,1fr)); gap:.6rem; max-width:820px; }
.tile { background: var(--st-secondary-background-color); border-radius:14px; padding:.6rem .8rem; }
.lbl { font-size:.78rem; opacity:.75; } .val { font-size:1.5rem; font-weight:800; }
.spark { width:100%; max-width:820px; margin-top:.5rem; background: var(--st-secondary-background-color); border-radius:12px; }
"""

SHARED_JS = """
const VISION_URL = "https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@__VERSION__";
const MODEL_URL = "https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task";
let landmarkerPromise = null;

function getLandmarker(runningMode = "VIDEO", numFaces = 1) {
  if (!landmarkerPromise) {
    landmarkerPromise = (async () => {
      const vision = await import(VISION_URL + "/vision_bundle.mjs");
      const fileset = await vision.FilesetResolver.forVisionTasks(VISION_URL + "/wasm");
      const opts = (delegate) => ({
        baseOptions: { modelAssetPath: MODEL_URL, delegate },
        runningMode, numFaces,
      });
      try { return await vision.FaceLandmarker.createFromOptions(fileset, opts("GPU")); }
      catch (e) { return await vision.FaceLandmarker.createFromOptions(fileset, opts("CPU")); }
    })();
    landmarkerPromise.catch(() => { landmarkerPromise = null; });
  }
  return landmarkerPromise;
}

// A closed privacy cover makes many laptops send a flat grey picture with a small icon instead of the room.
const COVER_TEXT = "The camera cover is closed. Slide it open: it is the small switch at the camera above the screen.";
const coverCanvas = document.createElement("canvas"); coverCanvas.width = 32; coverCanvas.height = 24;
function coverClosed(video) {
  const c = coverCanvas.getContext("2d", { willReadFrequently: true });
  c.drawImage(video, 0, 0, 32, 24);
  const p = c.getImageData(0, 0, 32, 24).data, grey = [];
  let colour = 0;
  for (let i = 0; i < p.length; i += 4) {
    colour += Math.max(p[i], p[i + 1], p[i + 2]) - Math.min(p[i], p[i + 1], p[i + 2]);
    grey.push((p[i] + p[i + 1] + p[i + 2]) / 3);
  }
  const mid = [...grey].sort((a, b) => a - b)[grey.length >> 1];
  return colour / grey.length < 3 && mid > 25 && grey.filter((g) => Math.abs(g - mid) < 4).length > 0.9 * grey.length;
}

function cameraError(e) {
  if (!window.isSecureContext) return "The camera only works on https:// or http://localhost addresses.";
  switch (e && e.name) {
    case "NotAllowedError": return "Camera permission was denied. Allow camera access in your browser's site settings and press Start again.";
    case "NotFoundError": return "No camera was found on this device.";
    case "NotReadableError": return "The camera is being used by another application. Close it and try again.";
    case "OverconstrainedError": return "The camera does not support the requested settings.";
    default: return "Could not start the camera: " + (e && e.message ? e.message : e);
  }
}

""".replace("__VERSION__", VISION_VERSION)

_JS = SHARED_JS + """
const IRIS_MM = 11.7;
const RIGHT_EYE = [33, 160, 158, 133, 153, 144];
const LEFT_EYE = [362, 385, 387, 263, 373, 380];
const instances = new WeakMap();
const dist = (a, b) => Math.hypot(a.x - b.x, a.y - b.y);
function median(arr) { const s = [...arr].sort((a, b) => a - b); return s[Math.floor(s.length / 2)]; }

function setup(root) {
  const $ = (id) => root.querySelector("#" + id);
  const video = $("video"), overlay = $("overlay"), spark = $("spark");
  const ctx = overlay.getContext("2d"), sctx = spark.getContext("2d");
  const s = {
    cfg: {}, stream: null, raf: 0, running: false, landmarker: null, lastTime: -1,
    focal: null, ema: null, samples: 0, sum: 0, min: Infinity, tooClose: 0, noFace: 0, frames: 0,
    earHist: [], baseline: null, baseBuf: [], closedAt: null, blinks: 0, longClosures: 0,
    startedAt: 0, trackedFrom: 0, nextBreak: 0, breaks: 0, breakTimer: 0, emit: null,
  };

  function setStatus(t) { $("status").textContent = t; }
  function showWarning(t) { const w = $("warning"); w.hidden = !t; w.textContent = t || ""; }

  function labels() {
    if (s.cfg.mode === "blink") {
      $("l1").textContent = "Blinks"; $("l2").textContent = "Blinks / minute"; $("l3").textContent = "Next break in";
    } else {
      $("l1").textContent = s.focal ? "Distance" : "Distance (rough)";
      $("l2").textContent = "Average"; $("l3").textContent = "Time too close";
    }
  }

  async function start() {
    $("start").disabled = true;
    setStatus("Requesting camera permission…");
    try {
      if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) throw { name: "Unsupported", message: "This browser does not support camera access." };
      s.stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: "user", width: { ideal: 640 }, height: { ideal: 480 } }, audio: false });
    } catch (e) { setStatus(cameraError(e)); $("start").disabled = false; return; }
    video.srcObject = s.stream;
    try { await video.play(); } catch (e) {}
    setStatus("Loading the on-device face model (first time needs an internet connection)…");
    try { s.landmarker = await getLandmarker(); }
    catch (e) { setStatus("Could not load the face model. Check your internet connection and try again."); stopStream(); $("start").disabled = false; return; }
    Object.assign(s, { running: true, startedAt: performance.now(), trackedFrom: 0, samples: 0, sum: 0, min: Infinity,
      tooClose: 0, noFace: 0, frames: 0, baseline: null, baseBuf: [], blinks: 0, longClosures: 0, earHist: [], ema: null, breaks: 0 });
    s.nextBreak = s.startedAt + (s.cfg.breakMinutes || 20) * 60000;
    $("stop").disabled = false; $("calibrate").disabled = false;
    setStatus(s.cfg.mode === "blink" ? "Look at the screen normally. Calibrating open-eye baseline…" : "Tracking. Sit as you normally do.");
    loop();
  }

  function stopStream() {
    if (s.stream) s.stream.getTracks().forEach((t) => t.stop());
    s.stream = null; video.srcObject = null;
  }

  function summary() {
    const minutes = s.trackedFrom ? (performance.now() - s.trackedFrom) / 60000 : 0;
    return {
      mode: s.cfg.mode,
      duration_s: Math.round((performance.now() - s.startedAt) / 1000),
      calibrated: !!s.focal,
      avg_distance_cm: s.samples ? +(s.sum / s.samples / 10).toFixed(1) : null,
      min_distance_cm: isFinite(s.min) ? +(s.min / 10).toFixed(1) : null,
      too_close_pct: s.samples ? +(100 * s.tooClose / s.samples).toFixed(1) : null,
      min_allowed_cm: s.cfg.minDistance,
      face_detected_pct: s.frames ? +(100 * (1 - s.noFace / s.frames)).toFixed(1) : 0,
      blinks: s.blinks,
      blink_rate_per_min: minutes > 0.25 ? +(s.blinks / minutes).toFixed(1) : null,
      long_closures: s.longClosures,
      baseline_ear: s.baseline ? +s.baseline.toFixed(3) : null,
      breaks_prompted: s.breaks,
    };
  }

  function stop(emit = true) {
    const wasRunning = s.running;
    s.running = false; cancelAnimationFrame(s.raf); stopStream();
    clearInterval(s.breakTimer);
    $("start").disabled = false; $("stop").disabled = true; $("calibrate").disabled = true;
    showWarning(""); ctx.clearRect(0, 0, overlay.width, overlay.height);
    if (wasRunning && emit && s.emit) { s.emit("summary", summary()); setStatus("Stopped. Summary saved to your session. Camera is off."); }
  }

  function irisPx(lm, W, H) {
    const p = (i) => ({ x: lm[i].x * W, y: lm[i].y * H });
    return (dist(p(469), p(471)) + dist(p(474), p(476))) / 2;
  }
  function ear(lm, idx, W, H) {
    const p = idx.map((i) => ({ x: lm[i].x * W, y: lm[i].y * H }));
    return (dist(p[1], p[5]) + dist(p[2], p[4])) / (2 * dist(p[0], p[3]));
  }

  function drawSpark() {
    const w = spark.clientWidth || 500; spark.width = w;
    sctx.clearRect(0, 0, w, 70);
    const data = s.cfg.mode === "blink" ? s.earHist : [];
    if (!data.length) return;
    const max = Math.max(0.45, ...data);
    sctx.strokeStyle = getComputedStyle(root).getPropertyValue("--st-primary-color") || "#6FB3B6"; sctx.lineWidth = 2; sctx.beginPath();
    data.forEach((v, i) => { const x = (i / 149) * w, y = 66 - (v / max) * 60; i ? sctx.lineTo(x, y) : sctx.moveTo(x, y); });
    sctx.stroke();
    if (s.baseline) {
      const y = 66 - (s.baseline * s.cfg.earRatio / max) * 60;
      sctx.strokeStyle = "#e11d48"; sctx.setLineDash([4, 4]); sctx.beginPath(); sctx.moveTo(0, y); sctx.lineTo(w, y); sctx.stroke(); sctx.setLineDash([]);
    }
  }

  function process(res, now) {
    s.frames++;
    const W = video.videoWidth, H = video.videoHeight;
    if (overlay.width !== W) { overlay.width = W; overlay.height = H; }
    ctx.clearRect(0, 0, W, H);
    if (!res.faceLandmarks || !res.faceLandmarks.length) {
      s.noFace++;
      setStatus(coverClosed(video) ? COVER_TEXT : "No face detected — face the camera, improve the lighting, and keep your whole face in view.");
      return;
    }
    const lm = res.faceLandmarks[0];
    ctx.fillStyle = "#DCCBA8";
    for (const i of [...RIGHT_EYE, ...LEFT_EYE, 468, 473]) { ctx.beginPath(); ctx.arc(lm[i].x * W, lm[i].y * H, 2.5, 0, 6.3); ctx.fill(); }

    const iris = irisPx(lm, W, H);
    const f = s.focal || W / (2 * Math.tan((60 * Math.PI) / 360));
    const d = (f * IRIS_MM) / iris;
    s.ema = s.ema == null ? d : s.ema * 0.8 + d * 0.2;
    s.lastIris = iris;
    s.samples++; s.sum += s.ema; s.min = Math.min(s.min, s.ema);
    const tooClose = s.ema / 10 < s.cfg.minDistance;
    if (tooClose) s.tooClose++;

    const e = (ear(lm, RIGHT_EYE, W, H) + ear(lm, LEFT_EYE, W, H)) / 2;
    s.earHist.push(e); if (s.earHist.length > 150) s.earHist.shift();
    if (!s.baseline) {
      s.baseBuf.push(e);
      if (s.baseBuf.length >= 45) { s.baseline = median(s.baseBuf); s.trackedFrom = now; }
    } else {
      const thr = s.baseline * s.cfg.earRatio;
      if (e < thr && s.closedAt == null) s.closedAt = now;
      if (e >= thr && s.closedAt != null) {
        const dur = now - s.closedAt;
        if (dur >= 50 && dur <= 500) s.blinks++; else if (dur > 500) s.longClosures++;
        s.closedAt = null;
      }
    }

    if (s.cfg.mode === "blink") {
      const minutes = s.trackedFrom ? (now - s.trackedFrom) / 60000 : 0;
      $("v1").textContent = s.baseline ? s.blinks : "…";
      $("v2").textContent = minutes > 0.25 ? (s.blinks / minutes).toFixed(1) : "…";
      const left = Math.max(0, s.nextBreak - now) / 1000;
      $("v3").textContent = Math.floor(left / 60) + ":" + String(Math.floor(left % 60)).padStart(2, "0");
      if (now >= s.nextBreak && $("break").hidden) { $("break").hidden = false; s.breaks++; }
      setStatus(s.baseline ? "Tracking blinks. Keep working normally." : "Calibrating open-eye baseline… look at the screen.");
      showWarning(tooClose ? `You are about ${Math.round(s.ema / 10)} cm from the screen — move back a little.` : "");
    } else {
      $("v1").textContent = Math.round(s.ema / 10) + " cm";
      $("v2").textContent = Math.round(s.sum / s.samples / 10) + " cm";
      $("v3").textContent = ((100 * s.tooClose) / s.samples).toFixed(0) + " %";
      setStatus(s.focal ? "Tracking (calibrated)." : "Tracking (uncalibrated: estimate may be off by 20% or more — calibrate for accuracy).");
      showWarning(tooClose ? `Too close: about ${Math.round(s.ema / 10)} cm. Recommended: at least ${s.cfg.minDistance} cm.` : "");
    }
    drawSpark();
  }

  function loop() {
    if (!s.running) return;
    if (video.readyState >= 2 && video.currentTime !== s.lastTime) {
      s.lastTime = video.currentTime;
      const now = performance.now();
      try { process(s.landmarker.detectForVideo(video, now), now); }
      catch (e) { setStatus("Face tracking error: " + e.message); }
    }
    s.raf = requestAnimationFrame(loop);
  }

  $("start").onclick = start;
  $("stop").onclick = () => stop(true);
  $("calibrate").onclick = () => {
    const known = parseFloat($("known").value);
    if (!s.lastIris || !(known >= 20 && known <= 150)) { setStatus("Enter a distance between 20 and 150 cm while your face is detected."); return; }
    s.focal = (s.lastIris * known * 10) / IRIS_MM;
    s.ema = known * 10; s.samples = 0; s.sum = 0; s.min = Infinity; s.tooClose = 0;
    labels(); setStatus(`Calibrated at ${known} cm.`);
  };
  $("breakbtn").onclick = () => {
    let left = 20; $("breakbtn").disabled = true;
    clearInterval(s.breakTimer);
    s.breakTimer = setInterval(() => {
      left--; $("breakcount").textContent = left > 0 ? left + " s" : "Done — well rested!";
      if (left <= 0) {
        clearInterval(s.breakTimer); $("breakbtn").disabled = false;
        setTimeout(() => { $("break").hidden = true; $("breakcount").textContent = ""; }, 1500);
        s.nextBreak = performance.now() + (s.cfg.breakMinutes || 20) * 60000;
      }
    }, 1000);
  };

  return {
    update(cfg, emit) { s.cfg = cfg; s.emit = emit; labels(); },
    stop: () => stop(false),
  };
}

export default function (component) {
  const { data, parentElement, setTriggerValue } = component;
  let inst = instances.get(parentElement);
  if (!inst) { inst = setup(parentElement); instances.set(parentElement, inst); }
  inst.update({ mode: data.mode, minDistance: data.min_distance_cm, breakMinutes: data.break_minutes, earRatio: data.ear_ratio }, setTriggerValue);
  return () => { inst.stop(); instances.delete(parentElement); };
}
"""

_COMPONENT = st.components.v2.component("eyenova_face_monitor", html=_HTML, css=_CSS, js=_JS)


def face_monitor(
    mode: str,
    *,
    key: str,
    min_distance_cm: int = 50,
    break_minutes: float = 20,
    ear_ratio: float = 0.72,
    on_summary: Callable[[], None] | None = None,
):
    """Mount the on-device camera monitor. ``mode`` is 'distance' or 'blink'."""
    return _COMPONENT(
        key=key,
        data={
            "mode": mode,
            "min_distance_cm": min_distance_cm,
            "break_minutes": break_minutes,
            "ear_ratio": ear_ratio,
        },
        on_summary_change=on_summary or (lambda: None),
        height="content",
    )
