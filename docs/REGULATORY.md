# Regulatory pathway (preparation guide)

> EyeNova AI is **not** cleared or certified by any regulator. This document lists what is needed before it can be
> marketed or used clinically. Requirements depend on the country — confirm with a regulatory consultant.

## 1. Intended use (draft)
*EyeNova AI is software intended to support **preliminary self-screening** of visual function (distance and near
acuity, colour vision, central visual field distortion, astigmatism signs, contrast sensitivity) by adults on a
personal computer. It indicates when an eye examination may be advisable. It does **not** diagnose disease, does
**not** provide a prescription, and does **not** replace an eye examination.*

> **Review needed:** the glasses number check estimates a refractive value. This may change the intended use and the
> risk class. Get regulatory advice before offering it to patients, or remove the page.

Changing this wording (e.g. "diagnoses", "detects disease", "prescribes") changes the risk class.

## 2. Likely classification
| Region | Framework | Likely class for this intended use |
|---|---|---|
| EU | MDR 2017/745, Rule 11 (software) | Class IIa (information used for decisions) |
| USA | FDA SaMD / 21 CFR 886 (ophthalmic) | Class II; 510(k) or De Novo depending on predicate |
| UK | UKCA (MHRA) | Mirrors EU MDR classes |
| Pakistan | DRAP Medical Devices Rules 2017 | Class B (moderate risk) — confirm with DRAP |

## 3. What a submission needs — and what this project already provides
| Requirement | Standard | Status in this repository |
|---|---|---|
| Quality management system | ISO 13485 | **Not provided** (organisational) |
| Software lifecycle | IEC 62304 | Partial: modular code, 99 automated tests, CI, change history in docs |
| Risk management file | ISO 14971 | Draft: `docs/RISK_MANAGEMENT.md` |
| Usability engineering | IEC 62366-1 | **Not done** — needs formative and summative usability studies |
| Clinical evaluation / performance | MDR Annex XIV / FDA | **Not done** — use the built-in validation study module and `docs/VALIDATION_PROTOCOL.md` |
| Cybersecurity | IEC 81001-5-1, FDA premarket cybersecurity | Partial: `docs/SECURITY.md` controls implemented |
| Data protection | GDPR / HIPAA / local law | Partial: encryption, consent, retention, export/erasure, audit log |
| Labelling & instructions for use | MDR Annex I §23 | Partial: in-app instructions, disclaimers, FAQ |
| Post-market surveillance | MDR Art. 83–86 | **Not provided** — needs a complaint/incident process |

## 4. Suggested route
1. Freeze the intended use above.
2. Run the clinical validation study (ethics approval first).
3. Set up a QMS (or partner with a manufacturer that has one).
4. Complete usability studies and the risk file.
5. Engage a notified body (EU) or file with FDA/DRAP.
