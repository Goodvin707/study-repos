"""Три рекуррентные архитектуры с общей «обвязкой».

Меняется только рекуррентный слой. Эмбеддинг, Dropout и сигмоидный выход
совпадают, иначе сравнение архитектур смешивается с сравнением каркасов.
"""

from __future__ import annotations

import keras
from keras import layers


def build_model(config: dict, num_words: int) -> keras.Model:
    arch = config["arch"]
    maxlen = int(config["maxlen"])
    inputs = keras.Input(shape=(maxlen,), dtype="int32", name="tokens")
    x = layers.Embedding(
        input_dim=num_words,
        output_dim=int(config["emb_dim"]),
        mask_zero=True,
        name="embedding",
    )(inputs)
    x = layers.SpatialDropout1D(float(config["dropout"]), name="embed_dropout")(x)

    recurrent = _recurrent_layer(config)
    if config.get("bidirectional"):
        recurrent = layers.Bidirectional(recurrent, name=f"bi_{arch}")
    x = recurrent(x)
    x = layers.Dropout(float(config["dropout"]), name="head_dropout")(x)
    outputs = layers.Dense(1, activation="sigmoid", name="sentiment")(x)

    model = keras.Model(inputs, outputs, name=config["name"])
    model.compile(
        optimizer=keras.optimizers.Adam(learning_rate=float(config["learning_rate"])),
        loss="binary_crossentropy",
        metrics=["accuracy"],
    )
    return model


def _recurrent_layer(config: dict) -> keras.layers.Layer:
    units = int(config["units"])
    initializer = config.get("recurrent_initializer", "orthogonal")
    common = {
        "units": units,
        "recurrent_initializer": initializer,
    }
    arch = config["arch"]
    if arch == "rnn":
        return layers.SimpleRNN(**common, name="simple_rnn")
    if arch == "lstm":
        return layers.LSTM(**common, name="lstm")
    if arch == "gru":
        return layers.GRU(**common, name="gru")
    raise ValueError(f"Неизвестная архитектура: {arch}")
