# Datasets and pre-trained models

Rebuild everything from the original sources:

```powershell
.\.venv\Scripts\python.exe scripts\download_datasets.py
.\.venv\Scripts\python.exe scripts\train_models.py
```

`datasets/manifest.json` holds the address, size and SHA-256 fingerprint of every downloaded file.
`trained_models/metrics.json` holds every result below. The app shows them in **AI Lab → Trained models**.

## 1. Datasets
| Dataset | Files | Terms |
|---|---|---|
| **NHANES 2005-06 and 2007-08**, US CDC / NCHS: vision exam (`VIX`), age and sex (`DEMO`), diabetes (`DIQ`). `VIQ` (vision questions) is downloaded but not used by a model | `datasets/nhanes/*.xpt` | [NCHS Data User Agreement](https://www.cdc.gov/nchs/policy/data-user-agreement.html): statistical analysis and reporting only; never try to identify a person |
| **Orinda Longitudinal Study of Myopia**, 618-child subset from Hosmer, Lemeshow & Sturdivant, *Applied Logistic Regression* (3rd ed., 2013), via the R package `aplore3` | `datasets/myopia/myopia.rda` | Package is listed as GPL-3 |

## 2. Pre-trained models
| Model | Used for | Licence |
|---|---|---|
| MediaPipe Face Landmarker (Google), loaded by the browser | Distance, blinks, camera check | See Google's model card |
| YuNet `face_detection_yunet_2023mar` (OpenCV Zoo) | Face in the room photo check | MIT |
| all-MiniLM-L6-v2, quantised ONNX by Xenova | Symptoms in unusual wording | Apache-2.0 |

## 3. Refraction models (NHANES)
**Who:** people aged 12+ whose distance eyesight was tested without correction: they use none, or did not bring it.
People with refractive or cataract surgery were left out. Both eyes are used.
**Inputs:** eyesight of both eyes, age, sex, diabetes, whether they use distance glasses.
**Targets:** spherical equivalent (sphere + cylinder/2, plus-cylinder notation) ≤ −1.00 D; cylinder ≥ 1.00 D; the
spherical equivalent itself.
**Protocol:** trained on 2005-06 (7,749 eyes, 3,913 people). Algorithm, cut-off and range width were chosen by 5-fold
cross-validation there, keeping both eyes of a person together. Tested on 2007-08 (7,100 eyes, 3,595 different people).

| Test result | ROC AUC | Recall | Precision | F1 | Accuracy | Baseline accuracy |
|---|---|---|---|---|---|---|
| Short sight (random forest) | 0.910 | 0.796 | 0.415 | 0.546 | 0.861 | 0.895 |
| Astigmatism (random forest) | 0.742 | 0.848 | 0.349 | 0.495 | 0.584 | 0.760 |

The baseline always answers "no". It is more accurate only because most eyes are normal; its recall is 0.

| Power (gradient boosting) | MAE | RMSE | R² | Within 0.50 D | Within 1.00 D |
|---|---|---|---|---|---|
| Trained model | 0.527 | 0.917 | 0.234 | 65 % | 87 % |
| Baseline (always the average) | 0.639 | 1.048 | −0.001 | 62 % | 83 % |

R² is low, so the app shows a range instead of a number. The 80 % range contained 79 % of test eyes.

**Check of the Glasses number formula:** on 1,249 short-sighted test eyes with blurred vision, its letter formula was
wrong by 0.73 D on average and the trained model by 0.75 D. The formula was not fitted to these data.

## 4. Child myopia risk (Orinda)
Inputs are the nine questions a parent can answer. 494 children for training, 124 for testing, random forest.
**Test ROC AUC 0.642 (95 % interval 0.51 to 0.77)**, recall 0.94, precision 0.17, F1 0.29. This is a weak model.
17 in 100 of its higher-risk group became short-sighted, against 6 in 100 of the lower-risk group.
Adding the clinic's refraction (`spheq`) raises cross-validated ROC AUC to 0.876. The app cannot measure it, so it is not used.

## 5. MiniLM symptom matching
On 22 separate sentences written to avoid the rule dictionary, the rules alone had recall 0; with MiniLM recall was
0.69 and precision 0.85. The similarity cut-off (0.45) was chosen on 18 other sentences. The developers wrote them all.

## 6. Neural network
A small network (inputs, 16 and 8 hidden neurons, 321 weights, Adam, early stopping) competes with the other algorithms in
cross-validation: ROC AUC 0.908 for short sight (random forest 0.912), 0.759 for astigmatism (0.763), MAE 0.512 D for power
(gradient boosting 0.497). It was not better, so the app uses the others. On the test people it scored 0.905 and 0.731.

## 7. AI assistant
MiniLM turns the question and the example questions of each checked answer into vectors; the closest answer is returned if the
similarity is at least 0.35, otherwise the assistant says it does not know. It never writes new text. The symptom reader
runs first on messages about the person. The cut-off was chosen on 20 questions. On 26 other questions it answered 19 of 20
correctly and refused all 6 off-topic ones. The developers wrote all of them.

## 8. What does not use a dataset, and why
Visual acuity, near vision, colour, contrast, Amsler and astigmatism dial tests are **scored by published clinical rules**.
No suitable public set of labelled on-screen test answers was found, and the rules can be checked by hand.
The referral model still needs real clinician-labelled cases (at least 40).

## 9. Limits
* NHANES describes the US population of 2005-2008. Survey weights were not used, so results describe the sample.
* Refraction came from an autorefractor; the codebook mentions no eye drops, so young people may read too short-sighted.
* NHANES measured eyesight on a clinic machine. EyeNova measures it on a screen, so real accuracy will be lower.
* Not clinically validated. None of the outputs is a prescription or a diagnosis.
