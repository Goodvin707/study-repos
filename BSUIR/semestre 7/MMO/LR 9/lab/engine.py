"""Обучение одной конфигурации и подсчёт тестовых метрик.

Веса для оценки — чекпоинт с лучшей accuracy на валидации, а не последняя
эпоха. Кривые по всем эпохам при этом сохраняются целиком.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field

import numpy as np
from keras import callbacks
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)

from lab.models import build_model


@dataclass
class BestValWeights(callbacks.Callback):
    best_accuracy: float = field(default=-1.0)
    best_epoch: int = field(default=0)
    weights: list | None = field(default=None)

    def on_epoch_end(self, epoch, logs=None):
        logs = logs or {}
        accuracy = float(logs.get("val_accuracy", -1.0))
        if accuracy > self.best_accuracy:
            self.best_accuracy = accuracy
            self.best_epoch = int(epoch) + 1
            self.weights = self.model.get_weights()


def train_and_evaluate(config: dict, data: dict, num_words: int, seed: int) -> dict:
    import keras

    keras.utils.set_random_seed(seed)
    model = build_model(config, num_words=num_words)
    trainable = int(sum(np.prod(weight.shape) for weight in model.trainable_weights))
    keeper = BestValWeights()
    started = time.perf_counter()
    history = model.fit(
        data["x_train"],
        data["y_train"],
        validation_data=(data["x_val"], data["y_val"]),
        epochs=int(config["epochs"]),
        batch_size=int(config["batch_size"]),
        callbacks=[keeper],
        verbose=2,
    )
    seconds = time.perf_counter() - started
    if keeper.weights is not None:
        model.set_weights(keeper.weights)

    probabilities = model.predict(data["x_test"], batch_size=256, verbose=0).reshape(-1)
    probabilities = np.nan_to_num(probabilities, nan=0.5, posinf=1.0, neginf=0.0)
    y_true = data["y_test"].astype(np.int32)
    y_pred = (probabilities >= 0.5).astype(np.int32)
    matrix = confusion_matrix(y_true, y_pred, labels=[0, 1])
    test_loss = _binary_crossentropy(y_true, probabilities)

    result = {
        "name": config["name"],
        "arch": config["arch"],
        "params": {key: _jsonable(value) for key, value in config.items()},
        "trainable_params": trainable,
        "seconds": round(seconds, 2),
        "history": {key: [float(value) for value in values] for key, values in history.history.items()},
        "best_epoch": int(keeper.best_epoch),
        "best_val_accuracy": float(keeper.best_accuracy),
        "test": {
            "loss": float(test_loss),
            "accuracy": float(accuracy_score(y_true, y_pred)),
            "precision": float(precision_score(y_true, y_pred, zero_division=0)),
            "recall": float(recall_score(y_true, y_pred, zero_division=0)),
            "f1": float(f1_score(y_true, y_pred, zero_division=0)),
            "roc_auc": float(roc_auc_score(y_true, probabilities)),
            "confusion_matrix": matrix.astype(int).tolist(),
        },
    }
    return model, result, probabilities


def _binary_crossentropy(y_true: np.ndarray, probabilities: np.ndarray) -> float:
    probs = np.clip(probabilities, 1e-7, 1 - 1e-7)
    loss = -(y_true * np.log(probs) + (1 - y_true) * np.log(1 - probs))
    return float(loss.mean())


def _jsonable(value):
    if isinstance(value, (np.floating, np.integer)):
        return value.item()
    return value
