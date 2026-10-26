"""Real, runnable text classification training — stdlib only.

This is a small-scale multinomial Naive Bayes text classifier
implemented in pure Python. It trains on a real local dataset file
(JSONL: one ``{"text": ..., "label": ...}`` object per line), learns
actual token counts from that data, and saves the trained parameters
as a JSON artifact through the model lab registry. There are no fake
weights and no invented metrics: every parameter in the artifact is
counted from the training file.

This is NOT LLM training. It is a small classifier suitable for
labeling short messages (the shipped dataset distinguishes benign
agent messages from suspicious ones). It runs on CPU in milliseconds
and exists so the training/evaluation loop is real end to end.
"""

from __future__ import annotations

import json
import math
import re
from collections import Counter, defaultdict

from model_lab.registry.registry import ArtifactRegistry


def tokenize(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


def load_dataset(path: str) -> list[dict]:
    """Load a JSONL dataset file. Each line: {"text": str, "label": str}."""
    rows = []
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


class NaiveBayesClassifier:
    """Multinomial Naive Bayes with Laplace smoothing (alpha=1.0)."""

    def __init__(self, alpha: float = 1.0) -> None:
        self.alpha = alpha
        self.labels: list[str] = []
        self.priors: dict[str, float] = {}
        self.token_counts: dict[str, dict[str, int]] = {}
        self.total_tokens: dict[str, int] = {}
        self.vocab: set[str] = set()

    def train(self, rows: list[dict]) -> "NaiveBayesClassifier":
        label_counts: Counter = Counter()
        token_counts: dict[str, Counter] = defaultdict(Counter)
        for row in rows:
            label = row["label"]
            label_counts[label] += 1
            for token in tokenize(row["text"]):
                token_counts[label][token] += 1
                self.vocab.add(token)
        total = sum(label_counts.values())
        if total == 0:
            raise ValueError("cannot train on an empty dataset")
        self.labels = sorted(label_counts)
        self.priors = {label: count / total for label, count in label_counts.items()}
        self.token_counts = {label: dict(counter) for label, counter in token_counts.items()}
        self.total_tokens = {
            label: sum(counter.values()) for label, counter in token_counts.items()
        }
        return self

    def _log_prob(self, tokens: list[str], label: str) -> float:
        vocab_size = len(self.vocab)
        total = self.total_tokens[label]
        counts = self.token_counts[label]
        score = math.log(self.priors[label])
        for token in tokens:
            count = counts.get(token, 0)
            score += math.log((count + self.alpha) / (total + self.alpha * vocab_size))
        return score

    def predict(self, text: str) -> str:
        tokens = tokenize(text)
        return max(self.labels, key=lambda label: self._log_prob(tokens, label))

    def predict_proba(self, text: str) -> dict[str, float]:
        tokens = tokenize(text)
        scores = {label: self._log_prob(tokens, label) for label in self.labels}
        best = max(scores.values())
        weights = {label: math.exp(score - best) for label, score in scores.items()}
        total = sum(weights.values())
        return {label: weight / total for label, weight in weights.items()}

    def to_dict(self) -> dict:
        return {
            "model_type": "naive_bayes",
            "alpha": self.alpha,
            "labels": self.labels,
            "priors": self.priors,
            "token_counts": self.token_counts,
            "total_tokens": self.total_tokens,
            "vocab": sorted(self.vocab),
        }

    @classmethod
    def from_dict(cls, data: dict) -> "NaiveBayesClassifier":
        model = cls(alpha=data.get("alpha", 1.0))
        model.labels = list(data["labels"])
        model.priors = dict(data["priors"])
        model.token_counts = {k: dict(v) for k, v in data["token_counts"].items()}
        model.total_tokens = dict(data["total_tokens"])
        model.vocab = set(data["vocab"])
        return model


def train_and_save(
    dataset_path: str,
    name: str,
    version: str,
    data_dir: str | None = None,
    alpha: float = 1.0,
) -> dict:
    """Train on a dataset file and save the artifact via the registry.

    Returns the registry record. The artifact JSON on disk holds the
    real learned parameters; nothing is invented.
    """
    rows = load_dataset(dataset_path)
    model = NaiveBayesClassifier(alpha=alpha).train(rows)
    registry = ArtifactRegistry(data_dir)
    return registry.register(
        name, version, metrics={"train_rows": len(rows)}, artifact=model.to_dict()
    )
