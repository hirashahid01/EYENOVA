# EyeNova AI — testing report

**Date:** 2026-12-27 · **Environment:** Windows 10, Python 3.14.11, Streamlit 1.69.0, NumPy 2.5.5,
pandas 3.1.2, OpenCV 5.1 (headless) · **Command:** `python -m pytest -q`

## Result

**119 passed, 0 failed** (≈15 s).

## Automated tests

| File | Tests | Covers |
|---|---|---|
| `tests/test_engines.py` | 30 | Calibration ratio and bounds; visual-angle maths (6/6 at 6 m = 8.73 mm); Amsler 1° distance (28.6 cm); optotype sizes; Snellen/decimal conversions; drawable-line filter; perfect reader (−0.1 logMAR, ceiling flag); letter-by-letter score with stop rule (0.30 logMAR); first-line failure; no repeated orientations; interocular flag; WHO bands; colour plates are true confusion pairs (simulated difference < 1e-4); deterministic plate rendering; colour scoring (normal / red-green / invalid control); Amsler evaluation and small-screen geometry; clock-hour → meridian; astigmatism outcomes; contrast quantisation (no duplicate grey levels, achieved ≈ nominal); 48.9 mm letters; 2-of-3 rule; not measurable; ceiling |
| `tests/test_data.py` | 7 | PBKDF2 hash/verify; username/password validation; user lifecycle; case-insensitive unique usernames; session save/list/delete; users cannot delete others' sessions; cascade delete of all data with the account; SQL-injection attempt; report sections (no overall score, interocular warning); history flattening and comparison direction (better/worse) |
| `tests/test_app.py` | 27 | Every one of the 18 pages renders without exceptions (Streamlit AppTest); disclaimer gate then calibration gate; full visual-acuity run through the UI buttons; full colour test run; contrast run; calibration save; results page sections; registration + login |

## Manual browser testing (built-in Chromium browser)

| Check | Result |
|---|---|
| Home, navigation, glass design | Pass |
| Calibration rectangle + save + ruler | Pass |
| Tumbling E drawn at calibrated size; on-screen buttons and **arrow keys** answer | Pass |
| Colour plates render; answer buttons | Pass |
| Amsler grid and clock dial render at calibrated size | Pass |
| Results dashboard → *Save to this browser* writes `localStorage` | Pass |
| History reads `localStorage` after a full reload; ECharts acuity/contrast charts; compare table; *Delete all* empties storage | Pass |
| MediaPipe library + face model download and initialise in the browser (secure context) | Pass |
| Mobile viewport (375 px): layout stacks, hero art hidden | Pass (after fix) |

### Bugs found and fixed during testing

1. `st.html` strips inline `<svg>` → all stimuli and icons switched to `<img>` data URIs.
2. Hero decoration overlapped text on phones → inline style overrode the media query; fixed.
3. Acuity answer buttons truncated on narrow layouts → fixed-width answer pad.
4. Test assertion wording mismatch in `test_app.py` (test bug, not app bug).

### Not tested automatically (needs a person and a webcam)

* Live camera tracking accuracy (distance and blinks) — requires a real face; the camera was not switched on
  during automated checks. Model loading, permissions/error paths and the summary hand-off are implemented.
* Firefox and Safari: the app uses standard APIs (WebAssembly, getUserMedia, localStorage); test before a
  demonstration.
* Clinical validity: **no clinical validation has been performed**.

### Manual demo checklist

1. Calibrate with a real card; verify the ruler with a real ruler (should be 10 cm).
2. Visual acuity right then left at 3 m with a helper or wireless keyboard.
3. Colour, Amsler (both eyes), astigmatism (both eyes), contrast.
4. Results → save to browser and (logged in) to account; download report.
5. Distance: start camera, calibrate at 50 cm, move to 30 cm → warning appears; stop → summary saved.
6. Blink: 3 minutes, interval 1 min → reminder appears; stop → summary saved.

### Usability fixes (user feedback, 2026-12-27)

5. Home feature cards were not clickable and links looked like plain text → real buttons on the hero and on every card.
6. Test pages needed a checkbox before the greyed-out continue button → one "I understand — start the test" button.
7. Calibration blocked tests → "Calibrate now" (returns you to the test afterwards) or "Skip — use a standard size" (marked approximate).
8. A page refresh lost calibration and disclaimer → both are now remembered in the browser's localStorage.
9. Failing the largest acuity line showed "6/75.5" → now "worse than 6/60".

### Clinical upgrade (2026-12-27)

New: patient intake, ETDRS crowded-line acuity with binocular and pinhole testing, N-notation near vision, laboratory
result table with reference intervals and flags, hospital-style PDF report ("AI generated" footer on every page),
clinic website layout (emergency bar, departments, patient journey, FAQ, footer). New tests in `tests/test_clinical.py`
(pinhole rule, near-vision sizing/scoring, patient model and risk notes, lab flags, PDF generation) and UI tests for
the near-vision flow and results page. Older saved sessions without the new fields still render (backward compatible).

### UI/UX redesign (2026-12-27)

New design system (docs/DESIGN_SYSTEM.md): palette tokens, Poppins/Inter, top glass navigation with dropdowns, per-page
themes. New pages: AI analysis (real staged scoring), medical report (HTML document + PDF + print), contact (stored in
SQLite), profile & settings, password recovery (one-time recovery code), 404. Previous controls on acuity and colour tests.
Browser QA: home, navigation dropdowns, clinical theme, dashboard, analysis run, results charts, report, contact, safety,
login, 404, footer links, and mobile (375 px, no horizontal overflow). 83 automated tests pass.

### Patient records, question rotation, simpler text (2026-12-27)

- **Patient records (staff):** every completed test creates/updates one record per visitor session in SQLite
  (`patient_records`). Staff page protected by a hashed staff password; search, abnormal filter, row selection,
  PDF download, ZIP of all filtered PDFs, delete. Disclosed in the privacy policy and consent texts.
- **Question rotation:** 25 question sets per test (`test_rotation` table). Colour vision: 200 unique plates;
  reading card: 250 unique sentences; acuity and contrast: unique optotype/letter sequences. Sets repeat only after 25 tests.
  Amsler grid and astigmatism dial are standard charts and do not change.
- **Simpler text:** disclaimers, results, test help and page text shortened to short points.
- Browser check: colour test showed set 1 then set 2 with different numbers; record R-00001 appeared on the staff page
  with PDF download. 87 automated tests pass.

### Industry upgrade (2026-12-28)
New: encryption at rest with automatic migration, audit log, staff accounts and roles, lockouts, staff session timeout,
data retention, backups, validation study statistics, reliability rating, Docker/CI/ops files, regulatory documents.
New tests: `tests/test_industrial.py` (encryption on disk, migration, patient & staff lockout, roles, legacy password
migration, audit, retention, backup, encrypted contact messages, Bland–Altman / sensitivity / specificity / kappa,
study end-to-end, reliability) and UI tests for staff sign-in, role restriction and session timeout.
Browser check: first-admin setup, staff sign-in, audit log entries, security status. 99 automated tests pass.
Docker build not tested locally (Docker not installed); CI builds it on GitHub.

### AI upgrade (2026-12-29)
New `tests/test_ai.py` (16 tests): psychometric function limits, Bayesian posterior update, QUEST+ convergence at
three acuities, QUEST+ beats ETDRS chart in simulation, adaptive test undo/result, NLP negation / triage / spelling /
duration / context, NLP dev and held-out evaluation floors, feature extraction, ML refuses small data, ML training +
calibration + explanation + persistence, ML dataset from database labels, OpenCV checks and image decoding.
UI tests: AI adaptive acuity flow, intake free-text NLP, AI Lab buttons. Browser check: AI Lab adaptive chart,
benchmark (43% lower error, 31% fewer letters), NLP highlighting and triage.
Found and fixed during testing: NLP gaps on the development set; session-state key clash on the AI Lab benchmark
button; empty posterior chart; incomplete records breaking the records table.
