# Known limitations (read before demonstrating)

1. **Not clinically validated.** Sensitivity/specificity are unknown. Never present results as a diagnosis.
2. **No prescriptions.** The glasses number check is an unvalidated estimate of minus sphere only. It assumes a 4 mm
   pupil and relies on a self-measured distance. Plus numbers, CYL and AXIS are not measured; small numbers can be missed.
   The models trained on NHANES and Orinda data have their own limits: see `docs/DATASETS.md`.
3. **Calibration-dependent.** Wrong card matching, browser zoom changes, or a different monitor invalidate sizes.
4. **Screen resolution.** Optotypes below ~10 CSS px are not drawn; small or low-resolution screens cannot test
   the finest acuity lines at short distances.
5. **Distance is self-measured** for acuity, Amsler and contrast tests.
6. **Colour plates** are original generated plates, not Ishihara; monitor gamut, white point and filters change
   them. Tritan plates are less selective than protan/deutan plates.
7. **Contrast** is limited by 8-bit displays (~1 % minimum contrast) and by real displays deviating from sRGB.
8. **Self-reported tests** (Amsler, astigmatism) depend on understanding and attention.
9. **Camera features** are approximations: iris size varies between people (~±0.5 mm), head pose, lighting and
   glasses glare affect landmarks; blink rate is not a clinical measure of eye fatigue or dry eye. They need an
   internet connection the first time to download MediaPipe and the face model (CDN).
10. **Streamlit Community Cloud** storage is not persistent for SQLite.
11. **Browser history** lives only in that browser on that device and disappears if site data is cleared.
