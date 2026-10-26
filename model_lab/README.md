# Model lab

Real, small-scale, stdlib-only training and evaluation — **not LLM
training**:

- `datasets/` — small local JSONL datasets (`train.jsonl`, 20 rows;
  `heldout.jsonl`, 10 rows) of benign vs suspicious agent messages,
  plus a README stating the dataset's limits. Training examples only;
  nothing here is a production detection claim.
- `training/` — a real pure-Python multinomial Naive Bayes text
  classifier (`NaiveBayesClassifier`): learns token counts from a
  dataset file, saves the trained parameters as a JSON artifact via
  the registry (`train_and_save`). No fake weights, no invented
  metrics.
- `evaluation/` — metrics computed from actual model outputs:
  exact-match accuracy (`evaluate`), per-class precision/recall/F1
  plus macro averages (`classification_report`), and
  `evaluate_classifier` which runs a trained artifact over held-out
  rows and reports those metrics.
- `registry/` — artifact registry persisted to disk under the shared
  data directory (`artifacts/` + `index.json`); artifacts hold real
  learned parameters.
