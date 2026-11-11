"""Список экспериментов лабораторной.

Базовая конфигурация общая. Меняется один фактор за раз, чтобы отличие
в качестве можно было отнести к конкретной настройке, а не к пачке
одновременных правок.
"""

from __future__ import annotations


def _base(**overrides):
    config = {
        "name": "lstm",
        "arch": "lstm",
        "maxlen": 200,
        "emb_dim": 64,
        "units": 64,
        "dropout": 0.3,
        "learning_rate": 1e-3,
        "batch_size": 128,
        "epochs": 5,
        "recurrent_initializer": "orthogonal",
        "bidirectional": False,
    }
    config.update(overrides)
    return config


# Порядок фиксирован: сначала три архитектуры при одинаковых гиперпараметрах,
# затем длина последовательности (и для SimpleRNN, и для LSTM — это прямой
# эксперимент на затухание градиента), затем эмбеддинг, шаг обучения и batch.
EXPERIMENTS = [
    _base(name="simple_rnn", arch="rnn"),
    _base(name="lstm", arch="lstm"),
    _base(name="gru", arch="gru"),
    _base(name="simple_rnn_len80", arch="rnn", maxlen=80),
    _base(name="lstm_len80", arch="lstm", maxlen=80),
    _base(name="simple_rnn_len400", arch="rnn", maxlen=400),
    _base(name="lstm_len400", arch="lstm", maxlen=400),
    _base(name="lstm_emb16", emb_dim=16),
    _base(name="lstm_emb128", emb_dim=128),
    _base(name="lstm_lr_1e4", learning_rate=1e-4),
    _base(name="lstm_bs64", batch_size=64),
    _base(name="lstm_bs256", batch_size=256),
    _base(
        name="simple_rnn_glorot",
        arch="rnn",
        recurrent_initializer="glorot_uniform",
    ),
]

NUM_WORDS = 10_000
VAL_FRACTION = 0.2
SEED = 42
EPOCHS_DEFAULT = 5

ARCH_LABELS = {
    "rnn": "SimpleRNN",
    "lstm": "LSTM",
    "gru": "GRU",
}


def by_name(name: str) -> dict:
    for experiment in EXPERIMENTS:
        if experiment["name"] == name:
            return dict(experiment)
    known = ", ".join(item["name"] for item in EXPERIMENTS)
    raise KeyError(f"Неизвестный эксперимент {name!r}. Доступны: {known}")
