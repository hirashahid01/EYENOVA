# Clinical validation protocol (template)

Use with the in-app **Staff → Validation study** module, which stores clinician reference results and calculates
the statistics below automatically.

## 1. Objective
Measure how well EyeNova AI screening agrees with a full eye examination by a qualified optometrist or ophthalmologist.

## 2. Design
Prospective, single-site, diagnostic-accuracy study reported according to **STARD 2015**.
* **Index test:** EyeNova AI, done first, on a calibrated laptop in standard room lighting.
* **Reference standard:** same-day full eye examination (clinic logMAR chart, Ishihara 38-plate, Amsler/fundus,
  refraction). The examiner is **masked** to EyeNova results.

## 3. Participants
* Adults 18+, able to consent. Include people with and without known eye conditions.
* **Sample size:** at least **100** participants with **≥ 35 reference-positive** referrals. This gives a 95% CI of
  about ±10% for sensitivity around 90%.
* Exclude: acute eye emergencies (refer immediately), inability to use a computer.

## 4. Outcomes
| Outcome | Metric (calculated in the app) | Target (example) |
|---|---|---|
| Primary: referral decision | Sensitivity, specificity, PPV, NPV, accuracy (Wilson 95% CI), Cohen's kappa | Sensitivity ≥ 85%, specificity ≥ 80% |
| Distance acuity | Bland–Altman bias and 95% limits of agreement; % within 1 and 2 lines; MAE | Bias within ±0.05; 90% within 2 lines |
| Colour vision | Sensitivity, specificity, kappa | Sensitivity ≥ 85% for red-green |
| Amsler grid | Sensitivity, specificity, kappa (per eye) | Report descriptively |

Set the targets **before** the study starts.

## 5. Procedure
1. Obtain ethics committee approval and written informed consent.
2. Participant completes patient intake and EyeNova tests (note the record number).
3. Clinician performs the reference examination without seeing EyeNova results.
4. Clinician enters findings in **Validation study → Enter clinician reference**.
5. After enrolment: export the CSV from **Study results**, analyse, and report.

## 6. Ethics and data
Pseudonymised IDs, encrypted storage, audit trail of every access, right to withdraw, retention as approved by
the ethics committee.
