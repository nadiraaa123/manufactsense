# ML methodology

ManuSense uses two kinds of models:

1. **Supervised failure-risk model**, trained on the public AI4I 2020 dataset and applied to the demo machines' synthetic condition readings.
2. **Unsupervised anomaly detection** (Isolation Forest), run on demo condition readings and daily operations.

Every number on this page comes from `backend/app/ml/artifacts/failure_model_report.json`, which `python -m scripts.train_model` writes. The report is also served at `GET /api/v1/maintenance/model` and shown on the **Model report** tab. If you retrain, use the report rather than this page.

> **Read this first: three caveats that bound every result below.**
> 1. AI4I 2020 is itself **synthetic**: it was generated from documented failure rules. The engineered features (temperature difference, power, strain) mirror those rules almost exactly, so the scores **overstate** what you should expect on real machines.
> 2. Evaluation uses held-out AI4I rows only. Predictions for the 12 demo machines run on synthetic readings that the demo generator shaped on purpose (see *Demo episodes*). They show how the pipeline behaves; they are not evidence that it works.
> 3. Tree-ensemble probabilities are **not calibrated**. Treat them as risk scores for ranking, not as literal likelihoods.

---

## 1. Dataset

| | |
|---|---|
| Source | AI4I 2020 Predictive Maintenance Dataset, UCI ML Repository id 601, CC BY 4.0 (Matzka, 2020) |
| File | `backend/data/raw/ai4i2020.csv`. File sha256 starts with `1dcd9c32543beb77`. The report's `dataset.sha` (`5260faffb30b3a59`) hashes the *loaded DataFrame content*, so it detects changes that matter after parsing |
| Rows / failures | 10,000 / 339 (3.39%) |
| Product variants | L 6,000 · M 2,997 · H 1,003 |
| Failure modes | TWF 46 · HDF 115 · PWF 95 · OSF 98 · RNF 19 |
| Quality checks | 0 missing values, 0 duplicate UDIs. 9 failures have no mode flag and 18 rows have a mode flag but no failure, a known quirk of the dataset that is left as it is |

The UCI download host was unreachable from the build environment, so the CSV was rebuilt from public mirrors. It was accepted only after it matched every published count above. Provenance is recorded in `backend/data/README.md`.

## 2. Exploratory analysis (training data)

| Feature | Mean (no failure) | Mean (failure) | Correlation with failure |
|---|---|---|---|
| Torque [Nm] | 39.63 | 50.17 | 0.19 |
| Tool wear [min] | 106.69 | 143.78 | 0.105 |
| Rotational speed [rpm] | 1540.26 | 1496.49 | −0.044 |
| Air temperature [K] | 299.97 | 300.89 | 0.083 |
| Process temperature [K] | 310.00 | 310.29 | 0.036 |

Failure rate by variant: L 3.92%, M 2.77%, H 2.09%.

Linear correlations are weak because the failure mechanisms are **threshold and window** effects, not linear trends. Power failure happens outside a 3,500–9,000 W window, and heat-dissipation failure happens when ΔT < 8.6 K *and* rpm < 1,380. This is why rotational speed has the second-weakest correlation yet the highest importance (section 7).

## 3. Features

| Feature | Definition | Rationale |
|---|---|---|
| `type_code` | L=0, M=1, H=2 | variant quality affects the overstrain limit |
| raw inputs (5) | air & process temperature, rpm, torque, tool wear | as measured |
| `temp_diff_k` | process − air temperature | heat dissipation |
| `power_w` | torque × rpm × 2π / 60 | mechanical power |
| `strain_min_nm` | tool wear × torque | overstrain |

Feature code lives in `backend/app/ml/features.py` and is shared by training and inference, so the two cannot drift apart.

### Leakage controls

These columns are **excluded**: `udi` and `product_id` (identifiers, which carry the variant letter and row order), plus `twf`, `hdf`, `pwf`, `osf` and `rnf` (the failure-mode flags, which are recorded alongside the target and would give the answer away).

The engineered features are a **softer form of leakage**: they encode the generator's own rules. To make that visible, every algorithm is also trained on the raw inputs only. The difference is reported in section 6, not hidden.

## 4. Split and validation

- Stratified 80/20 hold-out (seed 42): 8,000 training rows (271 failures) and 2,000 test rows (68 failures). The test set is used **once**, for the final report.
- 5-fold stratified cross-validation on the training portion produces out-of-fold (OOF) predictions. Those drive both the **threshold choice** and **model selection**.
- Scaling (logistic regression only) runs inside a `Pipeline`, so it is fitted per fold.

## 5. Models and decision threshold

| Algorithm | Configuration |
|---|---|
| Logistic regression | `StandardScaler` + `class_weight="balanced"`, `C=1.0` (interpretable baseline) |
| Random forest | 400 trees, `min_samples_leaf=2`, `class_weight="balanced_subsample"` |
| XGBoost | 400 trees, `max_depth=4`, `learning_rate=0.05`, `subsample=0.9`, `colsample_bytree=0.9`, `scale_pos_weight = negatives/positives` |

**Why F2.** A missed failure (unplanned stoppage) costs more than an unneeded inspection, so recall carries more weight than precision. F2 counts recall twice as heavily. This 2:1 weighting is an **assumption**, not a measured cost ratio. A real plant would set it from its own downtime and inspection costs.

**Threshold.** The threshold for each model is the one that maximises F2 on its own OOF probabilities, so it never sees the test set.

**Selection rule.** Highest CV F2 among engineered-feature models, with PR-AUC as tie-break. The rule was fixed before the test set was scored.

## 6. Results (held-out test set, n = 2,000, 68 failures)

| Model | Features | CV F2 | Recall | Precision | F1 | F2 | ROC-AUC | PR-AUC | Threshold | TN / FP / FN / TP |
|---|---|---|---|---|---|---|---|---|---|---|
| **Random forest (selected)** | engineered | **0.857** | 0.824 | 0.933 | 0.875 | 0.843 | 0.978 | 0.876 | 0.406 | 1928 / 4 / 12 / 56 |
| XGBoost | engineered | 0.826 | 0.824 | 0.862 | 0.842 | 0.831 | 0.984 | 0.887 | 0.594 | 1923 / 9 / 12 / 56 |
| Logistic regression | engineered | 0.536 | 0.574 | 0.375 | 0.454 | 0.519 | 0.939 | 0.434 | 0.813 | 1867 / 65 / 29 / 39 |
| Random forest | raw only | 0.758 | 0.779 | 0.609 | 0.684 | 0.738 | 0.974 | 0.798 | 0.296 | 1898 / 34 / 15 / 53 |
| XGBoost | raw only | 0.755 | 0.794 | 0.675 | 0.730 | 0.767 | 0.974 | 0.807 | 0.623 | 1906 / 26 / 14 / 54 |
| Logistic regression | raw only | 0.501 | 0.544 | 0.352 | 0.428 | 0.491 | 0.908 | 0.392 | 0.809 | 1864 / 68 / 31 / 37 |

### How to read this honestly

- **Random forest and XGBoost are statistically indistinguishable here.** They miss the same number of test failures (12). XGBoost has slightly higher ROC-AUC and PR-AUC. At a naive 0.5 threshold, XGBoost catches 57 failures and the forest 55. With only 68 positives, one failure is about 1.5 recall points, so these gaps are noise. The forest won on the pre-registered CV rule, not because it is clearly better.
- **Engineered features add about 0.08 PR-AUC** for the tree models (0.876 vs 0.798). Part of that gain comes from the features restating the generator's rules (see the caveats at the top).
- **Logistic regression is far behind**, which confirms the threshold and window structure: a linear boundary cannot represent "power outside 3,500–9,000 W".
- **What 82% recall means:** at this threshold, roughly 1 in 6 failures in the AI4I test set is still missed. Random failures (RNF, 0.1% chance, no signal) cannot be predicted by construction.

## 7. Feature importance

Permutation importance on the test set: the drop in PR-AUC when each feature is shuffled (mean of 10 shuffles, `sklearn.inspection.permutation_importance`).

| Feature | Importance | ± std |
|---|---|---|
| Rotational speed | 0.396 | 0.026 |
| Temperature difference | 0.253 | 0.027 |
| Strain (wear × torque) | 0.148 | 0.009 |
| Power | 0.093 | 0.010 |
| Tool wear | 0.040 | 0.007 |
| Torque | 0.038 | 0.007 |
| Product variant | 0.027 | 0.012 |
| Air temperature | −0.015 | – |
| Process temperature | −0.016 | – |

Negative values mean shuffling made no difference, or slightly *helped*. The information in the absolute temperatures is already carried by `temp_diff_k`. Correlated features share importance, so these values rank features *given the others*, not on their own.

## 8. Risk levels and explanations

**Risk bands** (`risk_level` in `app/ml/inference/failure_predictor.py`):

| Level | Rule (selected model) |
|---|---|
| High | probability ≥ threshold (0.406) |
| Medium | ≥ threshold / 3 (0.135) |
| Low | below that |

The band for medium is a product choice that gives early warning. It was not optimised.

**Current machine risk** = the highest probability among a machine's **last 3** condition snapshots. Using the peak rather than the latest value stops a machine with a developing fault from flickering to "low" on one benign reading. The same rule drives machine status, the machine list, the maintenance page, the assistant and reports. A regression test checks that status and the displayed risk agree.

**Explanations: occlusion, not SHAP.** For each raw input, the input is replaced by its training median, the record is re-scored, and `impact = p(actual) − p(with median)` is reported. Positive impact means the actual value pushes risk up. This is cheap and model-agnostic, and easy to explain to an operator. Its limits:

- Inputs are occluded one at a time, so interactions are split arbitrarily. Two features that matter together can each look small.
- The median is a "typical" reference, not a causal counterfactual.
- **A counter-intuitive effect you will see:** a *higher* process temperature can show *negative* impact, i.e. it lowers risk. In AI4I, heat-dissipation failure depends on the temperature *difference*. Raising process temperature at a fixed air temperature widens the gap, and the generator treats that as safer. This is faithful to the dataset, not to physics. It is a good example of why AI4I results should not be carried over to a real line.

**Out-of-range inputs.** The what-if form and the API flag any input outside the training range (`out_of_range_inputs`) instead of extrapolating silently.

**Recommendations are rule-based, not generated.** `recommend_action` checks the AI4I mechanisms directly:

| Condition | Recommendation |
|---|---|
| ΔT < 9.0 K and rpm < 1,450 | inspect cooling and heat dissipation |
| power > 8,500 W or < 4,000 W | check spindle load and drive |
| strain > 85% of the overstrain limit (L 11,000 / M 12,000 / H 13,000 min·Nm) | plan a tool change and review feed rates |
| otherwise, tool wear ≥ 190 min | replace the cutting tool |

The margins (9.0 K vs the 8.6 K rule, 85% of the limit, and so on) are deliberately early. The urgency prefix follows the risk band: "Inspect before the next shift" for high, "Schedule an inspection this week" for medium.

## 9. Anomaly detection

Implemented in `backend/app/ml/anomaly.py`; runs as part of `POST /maintenance/rescore`, `scripts.score` and the seed.

1. **Per-machine baseline.** Each feature becomes a robust z-score against the machine's *own* median and MAD (× 1.4826, falling back to the standard deviation if MAD = 0, clipped at ±15). A fast machine is not flagged just for being fast.
2. **One Isolation Forest per domain** (300 trees, seed 42) over the relevant z-scores:

| Domain | Features | Contamination |
|---|---|---|
| machine_condition | ΔT, rpm, torque, power (per reading) | 0.5% |
| production | output per run hour (per machine-day) | 0.8% |
| downtime | downtime minutes | 0.8% |
| energy | kWh/unit, idle kWh share | 0.8% |
| quality | defect rate, output per run hour | 0.8% |

3. **Severity:** high if the largest |z| ≥ 6 or the score < −0.15, medium if |z| ≥ 4, otherwise low.
4. **Explanation:** names the most-deviating measurements with value vs. baseline, e.g. "Idle energy share 22.6% vs a typical 2.5% (15.0 robust SD above this machine's norm)" (B-02 on 12 Nov, during the line B material shortage). Rates are formatted as percentages.

**Limitations:** an anomaly is *unusual*, not necessarily faulty. Contamination is an assumed share, so the detector always finds roughly that many events even in a perfectly healthy month. The baseline includes the anomalous period itself, which dampens long-lasting shifts. No labels exist, so precision and recall cannot be measured. Anomalies have a triage status (open / acknowledged / resolved / dismissed) so a person makes the call.

## 10. Demo episodes (what the models are *expected* to find)

The synthetic generator (`backend/app/data_generation/synthetic.py`, seed 42) injects known patterns so that the detectors have something to find. **These answers are known in advance**, so finding them demonstrates the plumbing, not discovery.

| Machine | Window (2026) | Injected pattern | Expected signal |
|---|---|---|---|
| A-04 | 22–30 Nov | spindle vibration → open maintenance job | status *maintenance* |
| B-03 | 28 Oct – 30 Nov | cooling degradation (ΔT shrinks, low rpm) | rising HDF-type risk → *critical* |
| C-02 | 8–30 Nov | overload (torque ↑) | power/strain risk → *critical* |
| C-04 | 9–21 Sep | compressed-air leak (idle energy ↑) | energy anomalies |
| Line B | 12–13 Nov | material shortage | downtime/production anomalies |
| Line A | 4 Aug | long changeover | downtime anomaly |
| Line C | 15–16 Jul | material shortage | downtime anomaly |

## 11. Reproducing

```bash
cd backend
python -m scripts.train_model   # trains all six models, writes app/ml/artifacts/ + report
python -m scripts.score         # re-scores demo machines with the active model
pytest tests/test_ml.py -q   # leakage, threshold, explanation and anomaly tests
```

Library versions used for the committed artefact: scikit-learn 1.9.1, XGBoost 3.4.1, pandas 3.1.2. A `joblib` artefact is tied to the scikit-learn version, so retrain after upgrading.

## 12. What it would take to use this on a real line

- Real labelled failure history (work orders joined to sensor data), with a **time-based** split rather than a random one.
- A cost-derived recall/precision trade-off instead of the assumed F2.
- Probability calibration (isotonic or Platt) if the scores are to be shown as likelihoods.
- Drift monitoring on input distributions and a retraining policy.
- Validating anomaly alerts against maintainers' judgement to estimate precision.
