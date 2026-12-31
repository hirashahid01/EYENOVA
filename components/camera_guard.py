"""Live camera check shown on every eye-test page.

Uses the laptop camera to check HOW the test is being done: is a face in view, is only one person there, is the
person at the distance the test needs, and is the room bright enough. Everything runs in the browser (MediaPipe);
only small numeric summaries reach Python, where they feed the reliability rating.

Distance comes from the gap between the two iris centres (about 63 mm in adults): ``d = f * 63 / gap_px``. Without
calibration a 60 degree camera view is assumed, so the value is rough. "I measured it" stores the camera's real
focal ratio for this browser. For far tests the picture is cropped around the face (digital zoom), because the face
model only finds faces that fill a good part of the image.

It cannot see which eye is covered or whether glasses are worn.
"""

from __future__ import annotations

import streamlit as st

from components.face_monitor import SHARED_JS
from components.keypad import component_value

KEY = "camera_guard"

_HTML = """
<div class="cg">
  <div class="row">
    <button id="toggle" type="button">Turn on camera check</button>
    <span id="chips"></span>
    <button id="cal" type="button" hidden></button>
  </div>
  <div id="msg" role="status" aria-live="polite"></div>
  <video id="video" playsinline muted autoplay hidden></video>
</div>
"""

_CSS = """
.cg { font-family: var(--st-font, sans-serif); color: var(--st-text-color); background: var(--st-secondary-background-color);
  border-radius: 14px; padding: .6rem .8rem; }
.row { display: flex; flex-wrap: wrap; gap: .5rem; align-items: center; }
button { font: inherit; font-size: .88rem; padding: .35rem .8rem; border-radius: 10px; cursor: pointer;
  border: 1px solid var(--st-border-color, #9AA0A6); background: var(--st-background-color); color: var(--st-text-color); }
button:focus-visible { outline: 3px solid #DCCBA8; outline-offset: 2px; }
#chips { display: inline-flex; flex-wrap: wrap; gap: .4rem; }
.chip { font-size: .84rem; font-weight: 600; padding: .22rem .6rem; border-radius: 999px; }
.chip.ok { background: #DDF1E6; color: #1B5E40; } .chip.bad { background: #FBE0DE; color: #8E2A22; }
.chip.wait { background: #E8EAED; color: #3C4043; }
#msg { font-size: .86rem; margin-top: .35rem; } #msg:empty { display: none; }
video { width: 150px; border-radius: 10px; transform: scaleX(-1); margin-top: .45rem; }
video[hidden], button[hidden] { display: none; }
"""

_JS = SHARED_JS + """
const IPD_MM = 63, FOCAL_KEY = "eyenova_focal_ratio_v1", ON_KEY = "eyenova_guard_on";
const PERIOD_MS = 300, REPORT_MS = 15000;
// Centres of the zoomed-in areas searched for far or off-centre faces.
const TILES = [[.5, .5], [.3, .5], [.7, .5], [.5, .3], [.5, .7], [.14, .5], [.86, .5], [.3, .3], [.7, .3], [.3, .7], [.7, .7]];
const FAR_ZOOM = 4, SEARCH_STEPS = 5;
const instances = new WeakMap();
const read = (store, k) => { try { return store.getItem(k); } catch (e) { return null; } };
const write = (store, k, v) => { try { v === null ? store.removeItem(k) : store.setItem(k, v); } catch (e) {} };

function setup(root) {
  const $ = (id) => root.querySelector("#" + id);
  const video = $("video"), work = document.createElement("canvas"), tiny = document.createElement("canvas");
  const wctx = work.getContext("2d", { willReadFrequently: true });
  tiny.width = 32; tiny.height = 24;
  const tctx = tiny.getContext("2d", { willReadFrequently: true });
  const s = { cfg: {}, emit: null, stream: null, on: false, dead: false, timer: 0, model: null, zoom: 1,
              cx: 0.5, cy: 0.5, ema: null, gapRatio: null, misses: 0, tile: 0, otherAt: 0 };
  let stats;
  const reset = () => { stats = { frames: 0, face: 0, multi: 0, near: 0, dark: 0, sum: 0, n: 0, t0: Date.now(), sent: Date.now() }; };
  reset();
  const focal = () => parseFloat(read(window.localStorage, FOCAL_KEY)) || null;
  const metres = (cm) => cm >= 100 ? (cm / 100).toFixed(1) + " m" : Math.round(cm) + " cm";

  function chips(list) {
    const box = $("chips"); box.textContent = "";
    for (const [cls, text] of list) { const e = document.createElement("span"); e.className = "chip " + cls; e.textContent = text; box.append(e); }
  }
  function report() {
    if (!stats.frames || !s.emit) return;
    const pct = (v) => Math.round(100 * v / stats.frames);
    s.emit("summary", { test: s.cfg.test, seconds: Math.round((Date.now() - stats.t0) / 1000), face_pct: pct(stats.face),
      several_faces_pct: pct(stats.multi), dark_pct: pct(stats.dark), target_cm: s.cfg.target || null,
      in_range_pct: s.cfg.target && stats.n ? Math.round(100 * stats.near / stats.n) : null,
      avg_distance_cm: stats.n ? Math.round(stats.sum / stats.n) : null, calibrated: !!focal(), t: Date.now() });
    stats.sent = Date.now();
  }

  // Detect in one area of the picture (zoom 1 = all of it). Returns [{x, y, gap}] in video pixels.
  function detect(zoom, cx = 0.5, cy = 0.5) {
    const W = video.videoWidth, H = video.videoHeight, w = W / zoom, h = H / zoom;
    const x0 = Math.min(Math.max(cx * W - w / 2, 0), W - w), y0 = Math.min(Math.max(cy * H - h / 2, 0), H - h);
    work.width = 640; work.height = Math.round(640 * H / W);
    wctx.drawImage(video, x0, y0, w, h, 0, 0, work.width, work.height);
    const res = s.model.detect(work);
    return (res.faceLandmarks || []).map((lm) => {
      const a = lm[468], b = lm[473];
      return { x: x0 + (a.x + b.x) / 2 * w, y: y0 + (a.y + b.y) / 2 * h, gap: Math.hypot((a.x - b.x) * w, (a.y - b.y) * h) };
    });
  }

  function search() {
    let faces = detect(s.zoom, s.cx, s.cy);
    if (!faces.length) {
      const tries = [[1, .5, .5], [2.2, .5, .5]];
      for (let i = 0; i < 3; i++) tries.push([FAR_ZOOM, ...TILES[s.tile++ % TILES.length]]);
      for (const [z, x, y] of tries) { faces = detect(z, x, y); if (faces.length) { s.zoom = z; break; } }
    } else if (s.zoom > 1) {
      // The zoomed view follows one person, so look at one other area per step for a second person.
      const main = faces[0];
      const far = detect(FAR_ZOOM, ...TILES[s.tile++ % TILES.length]).some((o) => faces.every((f) => Math.hypot(o.x - f.x, o.y - f.y) > 2 * main.gap));
      if (far) s.otherAt = Date.now();
    }
    return faces;
  }

  function step() {
    if (!s.on || s.dead) return;
    s.timer = setTimeout(step, PERIOD_MS);
    if (video.readyState < 2 || !video.videoWidth) return;
    let faces = [];
    try { faces = search(); }
    catch (e) { $("msg").textContent = "Face check error: " + e.message; return; }
    tctx.drawImage(video, 0, 0, 32, 24);
    const px = tctx.getImageData(0, 0, 32, 24).data;
    let light = 0; for (let i = 0; i < px.length; i += 4) light += 0.299 * px[i] + 0.587 * px[i + 1] + 0.114 * px[i + 2];
    light /= px.length / 4;
    const dark = light < 50;
    if (!faces.length && ++s.misses <= SEARCH_STEPS) {   // still searching the picture: not a miss yet
      chips([["wait", "Looking for your face…"]]); return;
    }
    stats.frames++; if (dark) stats.dark++;
    const several = faces.length > 1 || Date.now() - s.otherAt < 5000;
    const list = [];
    let ok = !dark, msg = "";
    if (!faces.length) {
      ok = false; s.ema = null; s.otherAt = 0;
      const covered = coverClosed(video);
      list.push(["bad", covered ? "✗ Camera cover closed" : "✗ No face seen"]);
      msg = covered ? COVER_TEXT : "Sit in front of the camera with your face in view.";
    } else {
      s.misses = 0; stats.face++;
      const f = faces.reduce((a, b) => (b.gap > a.gap ? b : a));
      const W = video.videoWidth, H = video.videoHeight;
      s.cx = f.x / W; s.cy = f.y / H; s.gapRatio = f.gap / W;
      // Next view: zoom in on small (far) faces for a steadier distance, use the whole frame for large (near) ones.
      s.zoom = Math.min(FAR_ZOOM, Math.max(1, 0.1 / s.gapRatio));
      const cm = (focal() || 1 / (2 * Math.tan(Math.PI / 6))) * IPD_MM / s.gapRatio / 10;
      s.ema = s.ema == null ? cm : s.ema * 0.7 + cm * 0.3;
      stats.sum += cm; stats.n++;
      list.push(["ok", "✓ Face seen"]);
      if (several) { stats.multi++; ok = false; list.push(["bad", "✗ More than one face"]); msg = "Only the person being tested should be in view."; }
      const rough = focal() ? "" : "about ";
      if (s.cfg.target) {
        const tol = focal() ? 0.15 : 0.3, r = s.ema / s.cfg.target, inRange = Math.abs(r - 1) <= tol;
        if (Math.abs(cm / s.cfg.target - 1) <= tol) stats.near++;
        list.push([inRange ? "ok" : "bad", `${inRange ? "✓" : "✗"} Distance ${rough}${metres(s.ema)} (need ${metres(s.cfg.target)})`]);
        if (!inRange) { ok = false; msg = msg || (r < 1 ? "Move back from the screen." : "Move closer to the screen."); }
      } else list.push(["ok", `Distance ${rough}${metres(s.ema)}`]);
    }
    list.push(dark ? ["bad", "✗ Too dark"] : ["ok", "✓ Light"]);
    if (dark) msg = msg || "Switch on a room light.";
    chips(list);
    $("cal").hidden = !(s.cfg.target && s.gapRatio && faces.length && !several);
    $("msg").textContent = ok ? "" : msg;
    if (Date.now() - stats.sent > REPORT_MS) report();
  }

  async function start() {
    $("toggle").disabled = true; chips([["wait", "Starting camera…"]]); $("msg").textContent = "";
    try {
      if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) throw { message: "this browser does not support camera access." };
      const stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: "user", width: { ideal: 1280 }, height: { ideal: 720 } }, audio: false });
      if (s.dead) { stream.getTracks().forEach((t) => t.stop()); return; }
      s.stream = stream;
    } catch (e) { chips([["bad", "✗ Camera off"]]); $("msg").textContent = cameraError(e); $("toggle").disabled = false; write(window.sessionStorage, ON_KEY, null); return; }
    video.srcObject = s.stream; video.hidden = false;
    try { await video.play(); } catch (e) {}
    chips([["wait", "Loading face model…"]]);
    try { s.model = await getLandmarker("IMAGE", 2); }
    catch (e) { stop(); chips([["bad", "✗ Face model not loaded"]]); $("msg").textContent = "Check your internet connection and try again."; return; }
    if (s.dead) return;
    s.on = true; reset(); write(window.sessionStorage, ON_KEY, "1");
    $("toggle").disabled = false; $("toggle").textContent = "Turn off camera check";
    step();
  }
  function stop() {
    clearTimeout(s.timer); s.on = false;
    if (s.stream) s.stream.getTracks().forEach((t) => t.stop());
    s.stream = null; video.srcObject = null; video.hidden = true; s.ema = null;
    $("toggle").disabled = false; $("toggle").textContent = "Turn on camera check"; $("cal").hidden = true; $("msg").textContent = ""; chips([]);
  }

  $("toggle").onclick = () => {
    if (s.on) { report(); stop(); write(window.sessionStorage, ON_KEY, null); } else start();
  };
  $("cal").onclick = () => {
    write(window.localStorage, FOCAL_KEY, String(s.gapRatio * s.cfg.target * 10 / IPD_MM));
    s.ema = null; reset();
  };
  if (read(window.sessionStorage, ON_KEY)) start();   // stay on when moving between test pages

  return {
    update(cfg, emit) {
      if (s.cfg.test !== undefined && (s.cfg.test !== cfg.test || s.cfg.target !== cfg.target)) reset();
      s.cfg = cfg; s.emit = emit;
      if (cfg.target) $("cal").textContent = "I measured it: I'm at " + metres(cfg.target) + " now";
    },
    dispose() { s.dead = true; stop(); },
  };
}

export default function (component) {
  const { data, parentElement, setTriggerValue } = component;
  let inst = instances.get(parentElement);
  if (!inst) { inst = setup(parentElement); instances.set(parentElement, inst); }
  inst.update({ test: data.test, target: data.target_cm }, setTriggerValue);
  return () => { inst.dispose(); instances.delete(parentElement); };
}
"""

_COMPONENT = st.components.v2.component("eyenova_camera_guard", html=_HTML, css=_CSS, js=_JS)


def _store() -> None:
    summary = component_value(KEY, "summary")
    if summary and summary.get("test"):
        # Kept inside the results so it is saved with the session; it is not a test result itself.
        st.session_state.results.setdefault("camera_check", {})[summary["test"]] = {
            k: v for k, v in summary.items() if k not in ("test", "t")}


def camera_guard(test: str, target_cm: float | None = None) -> None:
    """Show the camera check. ``target_cm`` is the distance this test needs (None = only show the distance)."""
    _COMPONENT(key=KEY, data={"test": test, "target_cm": target_cm}, on_summary_change=_store, height="content")
    st.caption("Optional. Uses your laptop camera to check your face, distance and lighting. Video stays on this device. "
               "It cannot see which eye is covered.")
