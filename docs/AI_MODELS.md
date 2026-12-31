# EyeNova AI — AI models (Programming for Artificial Intelligence)

All AI code is plain Python in the `ai/` package. It runs on your own computer, with no paid API and no internet.

| File | AI technique | Python libraries |
|---|---|---|
| `ai/quest.py` | Bayesian inference, information theory (adaptive testing) | NumPy |
| `ai/nlp.py` | Natural-language processing: phrase matching, spelling correction, NegEx negation, rule-based triage | `re`, `difflib` |
| `ai/nlp_eval.py` | NLP evaluation: precision, recall, F1 on development and held-out sets | — |
| `ai/features.py` | Feature engineering (screening session → numeric vector) | — |
| `ai/referral_model.py` | Supervised machine learning: model comparison, cross-validation, calibration, explanations | scikit-learn, joblib |
| `ai/vision_check.py` | Computer vision: image statistics, Laplacian focus, face detection | OpenCV |
| `app_pages/ai_lab.py` | Interactive demonstrations and live metrics | Streamlit, Altair |

---

## 1. Bayesian adaptive visual acuity (QUEST+)

**Problem:** a fixed chart wastes letters that are far too easy or far too hard.

**Model:** 4-choice psychometric function
`P(correct | x) = 0.25 + (1 − 0.25 − 0.02) · 1 / (1 + e^−(x − t)/s)`.
In this formula, `x` is the letter size (logMAR), `t` is the patient's threshold, and `s` is the slope.

**Algorithm:**
1. Start with a prior over a grid of 181 thresholds × 4 slopes (a Gaussian prior on `t`).
2. For each possible letter size, compute the *expected entropy* of the posterior after a right or a wrong answer.
3. Show the size with the lowest expected entropy, i.e. the highest information gain.
4. Update the posterior with Bayes' rule: `posterior ∝ prior × likelihood`.
5. Stop when SD ≤ 0.05 logMAR (after at least 12 letters), or at 30 letters.
6. Report the posterior mean and the 95% credible interval.

**Evaluation:** a Monte-Carlo simulation with 150 virtual observers. This is a simulation, not patients.

| Method | RMSE (logMAR) | Bias | Letters per eye |
|---|---|---|---|
| AI adaptive (QUEST+) | **0.037** | −0.013 | **23.8** |
| ETDRS chart | 0.065 | +0.033 | 34.3 |

So in simulation it gives about **43% lower error using about 31% fewer letters**. Run it yourself: AI Lab → Adaptive testing → Run benchmark.

**Limits:** it assumes the observer follows a logistic function. It has not yet been tested on real patients.

**References:**
- Watson 2017, *J Vis* 17(3):10.
- Watson & Pelli 1983.
- Bach 1996 (FrACT).

## 2. Clinical NLP of symptoms

**Pipeline:**
1. Normalise the text.
2. Split it into clauses.
3. Fix spelling (difflib ratio ≥ 0.84, with common words protected).
4. Match phrases, longest first (~150 phrases → 16 concepts).
5. Detect negation with **NegEx**: a 6-token window before the concept, a 3-token window after it, and clause terminators such as "but".
6. Detect context: onset, duration, which eye, severity.
7. Triage with rules: emergency, urgent, routine or none.

**Evaluation:** on developer-written sentences, not patient data.

| Set | Precision | Recall | F1 | Negation | Triage |
|---|---|---|---|---|---|
| Development (28, used for tuning) | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| **Held-out (12, never tuned)** | **1.00** | **0.85** | **0.92** | **1.00** | **0.75** |

The held-out row is the honest estimate.

**Known errors:**
- "Without glasses the tv is blurry": the negation scope reaches too far.
- "burn" is missing from the vocabulary.
- "for two days" with sparks of light was not treated as acute.

**Limits:** English only and a fixed vocabulary.

**Reference:** Chapman et al. 2001, *J Biomed Inform* 34:301.

## 3. Machine-learning referral model

**Target:** the clinician's decision ("refer / needs eye care") entered on Staff → Validation study.

**Features (15):**
- Acuity of the worse eye, the better eye, and the difference between them
- Pinhole gain, near N size, contrast
- Colour, Amsler and astigmatism flags
- Age, diabetes, glaucoma risk
- Urgent symptoms, NLP triage
- Test-quality index

Missing tests are imputed and also get "was missing" indicator columns.

**Training:**
1. Train three candidate models: logistic regression, random forest and histogram gradient boosting.
2. Score each with stratified k-fold cross-validation using ROC-AUC, balanced accuracy, sensitivity, specificity and the Brier score.
3. Keep the best by ROC-AUC.
4. Calibrate it with Platt scaling (`CalibratedClassifierCV`).
5. Compute global permutation importance.
6. Save it with joblib, together with a JSON model card.

**Explanations:** for each prediction, every feature is replaced by the training median, and the change in probability is shown as "effect on risk".

**Data rule:** no fabricated clinical data. Training on real data is only allowed with **≥ 40 labelled cases** and **≥ 10 in each class**. The AI Lab also has a demo labelled *SIMULATION*. It uses virtual patients labelled by the screening rules plus 8% disagreement noise. On that demo the random forest scored CV ROC-AUC 0.86, logistic regression 0.84 and gradient boosting 0.81. These numbers only show that the pipeline works; they say nothing about clinical accuracy.

**Safety:**
- The model is decision support for staff, shown next to the rule-based result.
- The urgent-symptom rules always apply first.
- `joblib.load` is only used on the file this application wrote itself.

## 4. Camera environment check (OpenCV)

The check looks at one photo, analysed in memory and never saved. It measures:
- Brightness (CIELAB L\*)
- RMS contrast
- Glare (clipped V ≥ 250)
- Left–right evenness
- Laplacian-variance sharpness
- Faces

Face detection uses a Haar cascade (Viola-Jones) on OpenCV 4. OpenCV 5 moved cascades out of the main package, so there a YCrCb skin-region detector with morphology and contour-shape filtering is used instead. Thresholds are practical rules of thumb, not clinical cut-offs.

## 5. What is *not* AI here

The ETDRS scoring, Pelli-Robson rules, plate scoring and lab flags are deterministic clinical scoring rules, on purpose. They are standard methods and should not be "learned".
