"""Загрузка IMDB и кодирование текста тем же словарём, что и при обучении.

Индексы Keras устроены так: 0 — padding, 1 — старт последовательности,
2 — неизвестное слово, 3 зарезервирован. Ранг слова в словаре сдвинут на +3.
`num_words` отрезает редкие токены: индекс >= num_words заменяется на 2.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import numpy as np
from keras.datasets import imdb
from keras.utils import pad_sequences

TOKEN_RE = re.compile(r"[a-z0-9']+")

PAD_ID = 0
START_ID = 1
OOV_ID = 2


def tokenize(text: str) -> list[str]:
    return TOKEN_RE.findall(text.lower())


def encode_tokens(tokens: list[str], vocab: dict[str, int], maxlen: int) -> list[int]:
    """Кодирует токены так же, как pad_sequences(..., padding='pre', truncating='pre').

    У длинного отзыва сохраняется хвост: итог чаще сформулирован в конце.
    """
    sequence = [START_ID]
    for token in tokens:
        sequence.append(int(vocab.get(token, OOV_ID)))
    if len(sequence) >= maxlen:
        return sequence[-maxlen:]
    return [PAD_ID] * (maxlen - len(sequence)) + sequence


def encode_text(text: str, vocab: dict[str, int], maxlen: int) -> np.ndarray:
    ids = encode_tokens(tokenize(text), vocab, maxlen)
    return np.asarray([ids], dtype=np.int32)


def load_vocab(num_words: int) -> dict[str, int]:
    word_index = imdb.get_word_index()
    vocab: dict[str, int] = {}
    for word, rank in word_index.items():
        mapped = int(rank) + 3
        if mapped < num_words:
            vocab[word] = mapped
    return vocab


def save_vocab(path: Path, vocab: dict[str, int]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(vocab, ensure_ascii=False), encoding="utf-8")


def load_saved_vocab(path: Path) -> dict[str, int]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    return {word: int(index) for word, index in raw.items()}


def decode_sequence(sequence: np.ndarray, index_to_word: dict[int, str]) -> str:
    words = []
    for index in sequence:
        index = int(index)
        if index in (PAD_ID, START_ID):
            continue
        word = index_to_word.get(index, "<OOV>")
        if word == "br":
            continue
        words.append(word)
    return " ".join(words)


def invert_vocab(vocab: dict[str, int]) -> dict[int, str]:
    index_to_word = {PAD_ID: "<PAD>", START_ID: "<START>", OOV_ID: "<OOV>"}
    for word, index in vocab.items():
        index_to_word.setdefault(index, word)
    return index_to_word


def load_raw(num_words: int, seed: int, val_fraction: float, smoke: bool = False):
    (x_train, y_train), (x_test, y_test) = imdb.load_data(num_words=num_words)
    x_train = np.asarray(x_train, dtype=object)
    x_test = np.asarray(x_test, dtype=object)
    y_train = np.asarray(y_train, dtype=np.int32)
    y_test = np.asarray(y_test, dtype=np.int32)

    rng = np.random.default_rng(seed)
    permutation = rng.permutation(len(x_train))
    x_train = x_train[permutation]
    y_train = y_train[permutation]

    if smoke:
        x_train, y_train = x_train[:2500], y_train[:2500]
        x_test, y_test = x_test[:600], y_test[:600]
        val_fraction = 0.2

    val_size = int(round(len(x_train) * val_fraction))
    return {
        "x_train": x_train[val_size:],
        "y_train": y_train[val_size:],
        "x_val": x_train[:val_size],
        "y_val": y_train[:val_size],
        "x_test": x_test,
        "y_test": y_test,
    }


def lengths_of(sequences: np.ndarray) -> np.ndarray:
    return np.asarray([len(sequence) for sequence in sequences], dtype=np.int32)


def dataset_stats(raw: dict, num_words: int) -> dict:
    train_lengths = lengths_of(raw["x_train"])
    val_lengths = lengths_of(raw["x_val"])
    test_lengths = lengths_of(raw["x_test"])
    all_lengths = np.concatenate([train_lengths, val_lengths, test_lengths])

    def pack(labels: np.ndarray) -> dict:
        labels = np.asarray(labels)
        return {
            "count": int(labels.size),
            "positive": int(labels.sum()),
            "positive_rate": float(labels.mean()) if labels.size else 0.0,
        }

    def length_pack(values: np.ndarray) -> dict:
        return {
            "min": int(values.min()),
            "median": float(np.median(values)),
            "mean": float(values.mean()),
            "p90": float(np.percentile(values, 90)),
            "max": int(values.max()),
            "share_longer_than_80": float(np.mean(values > 80)),
            "share_longer_than_200": float(np.mean(values > 200)),
            "share_longer_than_400": float(np.mean(values > 400)),
        }

    return {
        "num_words": num_words,
        "train": pack(raw["y_train"]),
        "val": pack(raw["y_val"]),
        "test": pack(raw["y_test"]),
        "lengths": length_pack(all_lengths),
        "total_reviews": int(all_lengths.size),
    }


def pad_raw(raw: dict, maxlen: int) -> dict:
    def pad(sequences):
        return pad_sequences(
            sequences,
            maxlen=maxlen,
            padding="pre",
            truncating="pre",
            value=PAD_ID,
        ).astype(np.int32)

    return {
        "x_train": pad(raw["x_train"]),
        "y_train": raw["y_train"],
        "x_val": pad(raw["x_val"]),
        "y_val": raw["y_val"],
        "x_test": pad(raw["x_test"]),
        "y_test": raw["y_test"],
        "maxlen": maxlen,
    }
