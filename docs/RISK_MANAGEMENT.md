# Risk management (ISO 14971-style draft)

Severity: 1 negligible – 5 catastrophic. Probability: 1 rare – 5 frequent. Risk = S × P (before → after controls).

| # | Hazard / failure | Harm | S | P | Risk | Controls implemented | P after | Residual |
|---|---|---|---|---|---|---|---|---|
| 1 | False "normal" result (missed disease) | Delayed treatment | 4 | 3 | 12 | "Screening only" disclaimers on every page and report; urgent-care guidance; routine-exam advice even when normal; reliability rating | 2 | 8 — acceptable with validation data |
| 2 | Wrong optotype size (no / bad calibration) | Wrong acuity | 3 | 4 | 12 | Bank-card calibration gate; "approximate size" warning; reliability rating marks uncalibrated tests | 2 | 6 |
| 3 | Wrong viewing distance | Wrong acuity / Amsler | 3 | 3 | 9 | Distance shown per test; distance in report; reliability flags < 2 m | 2 | 6 |
| 4 | Screen colour / night-mode filter | False colour result | 2 | 4 | 8 | Control plates invalidate the test; instructions to disable filters | 2 | 4 |
| 5 | User guesses / inconsistent answers | Unreliable result | 3 | 3 | 9 | Consistency check (misses on large lines); reliability "Low" | 2 | 6 |
| 6 | Sudden-onset symptoms tested online | Delayed emergency care | 5 | 2 | 10 | Emergency banner on every page; intake flags urgent symptoms; Amsler abnormal → urgent advice | 1 | 5 |
| 7 | User reads the glasses number estimate as a prescription | Wrong glasses | 3 | 3 | 9 | Range instead of a single value; no number when the two methods disagree; "do not order glasses" notice on screen and in the report; no CYL/AXIS/plus | 2 | 6 |
| 8 | Data breach of health records | Privacy harm | 4 | 2 | 8 | Encryption at rest; hashed passwords; lockout; staff roles; audit log; retention | 1 | 4 |
| 9 | Lost encryption key | Data loss | 3 | 2 | 6 | Key via secret/env; backup instructions; admin warning | 1 | 3 |
| 10 | Software defect in scoring | Wrong result | 4 | 2 | 8 | 99 automated tests incl. scoring maths; CI on every change | 1 | 4 |
| 11 | Camera misuse fears | Loss of trust | 2 | 2 | 4 | On-device processing only; no video stored; privacy page | 1 | 2 |

**Overall:** residual risks are acceptable **only** for a screening tool with the stated intended use, and only after
the clinical validation study confirms sensitivity/specificity. Review this file whenever features or intended use change.
