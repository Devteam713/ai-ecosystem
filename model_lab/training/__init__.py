"""Training package: real stdlib Naive Bayes training."""

from model_lab.training.training import (
    NaiveBayesClassifier,
    load_dataset,
    train_and_save,
)

__all__ = ["NaiveBayesClassifier", "load_dataset", "train_and_save"]
