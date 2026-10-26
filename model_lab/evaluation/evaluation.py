"""Evaluation metrics computed from actual model outputs.

``evaluate`` keeps the original exact-match accuracy helper.
``classification_report`` computes accuracy, per-class precision,
recall, and F1, plus macro averages, from real predictions.
``evaluate_classifier`` runs a trained artifact over held-out rows and
reports those metrics — nothing here is invented.
"""


def evaluate(predictions, references) -> dict:
    """Return exact-match accuracy over paired lists."""
    predictions = list(predictions)
    references = list(references)
    if len(predictions) != len(references):
        raise ValueError("predictions and references must have the same length")
    if not predictions:
        raise ValueError("cannot evaluate empty lists")
    correct = sum(1 for p, r in zip(predictions, references) if p == r)
    return {"n": len(predictions), "correct": correct, "accuracy": correct / len(predictions)}


def classification_report(predictions, references) -> dict:
    """Accuracy + per-class precision/recall/F1 from real predictions."""
    predictions = list(predictions)
    references = list(references)
    if len(predictions) != len(references):
        raise ValueError("predictions and references must have the same length")
    if not predictions:
        raise ValueError("cannot evaluate empty lists")
    labels = sorted(set(references) | set(predictions))
    per_class = {}
    for label in labels:
        tp = sum(1 for p, r in zip(predictions, references) if p == label and r == label)
        fp = sum(1 for p, r in zip(predictions, references) if p == label and r != label)
        fn = sum(1 for p, r in zip(predictions, references) if p != label and r == label)
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        per_class[label] = {
            "precision": precision,
            "recall": recall,
            "f1": f1,
            "support": tp + fn,
        }
    correct = sum(1 for p, r in zip(predictions, references) if p == r)
    macro = {
        metric: sum(stats[metric] for stats in per_class.values()) / len(per_class)
        for metric in ("precision", "recall", "f1")
    }
    return {
        "n": len(predictions),
        "correct": correct,
        "accuracy": correct / len(predictions),
        "per_class": per_class,
        "macro_precision": macro["precision"],
        "macro_recall": macro["recall"],
        "macro_f1": macro["f1"],
    }


def evaluate_classifier(model, rows: list[dict]) -> dict:
    """Run a trained classifier over held-out rows and report real metrics."""
    predictions = [model.predict(row["text"]) for row in rows]
    references = [row["label"] for row in rows]
    return classification_report(predictions, references)
