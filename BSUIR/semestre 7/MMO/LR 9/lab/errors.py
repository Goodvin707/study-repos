"""Разбор неверных ответов: уверенные ошибки, пограничные и расхождение RNN с LSTM."""

from __future__ import annotations

import numpy as np

from lab.data import decode_sequence


def analyze_errors(
    sequences: np.ndarray,
    y_true: np.ndarray,
    probabilities: np.ndarray,
    index_to_word: dict[int, str],
    model_name: str,
    rnn_probabilities: np.ndarray | None = None,
    lstm_probabilities: np.ndarray | None = None,
) -> dict:
    y_true = np.asarray(y_true).astype(int)
    probabilities = np.asarray(probabilities).reshape(-1)
    predicted = (probabilities >= 0.5).astype(int)
    false_positive = np.where((predicted == 1) & (y_true == 0))[0]
    false_negative = np.where((predicted == 0) & (y_true == 1))[0]

    report = {
        "model": model_name,
        "counts": {
            "test": int(y_true.size),
            "false_positives": int(false_positive.size),
            "false_negatives": int(false_negative.size),
        },
        "false_positives": _examples(false_positive, sequences, y_true, probabilities, index_to_word),
        "false_negatives": _examples(false_negative, sequences, y_true, probabilities, index_to_word),
        "rnn_miss_lstm_hit": [],
    }

    if rnn_probabilities is not None and lstm_probabilities is not None:
        rnn_pred = (np.asarray(rnn_probabilities).reshape(-1) >= 0.5).astype(int)
        lstm_pred = (np.asarray(lstm_probabilities).reshape(-1) >= 0.5).astype(int)
        mask = (rnn_pred != y_true) & (lstm_pred == y_true)
        indices = np.where(mask)[0]
        report["counts"]["rnn_miss_lstm_hit"] = int(indices.size)
        report["rnn_miss_lstm_hit"] = _examples(
            indices,
            sequences,
            y_true,
            np.asarray(lstm_probabilities).reshape(-1),
            index_to_word,
            extra_probabilities={
                "simple_rnn": np.asarray(rnn_probabilities).reshape(-1),
                "lstm": np.asarray(lstm_probabilities).reshape(-1),
            },
        )
    return report


def _examples(indices, sequences, y_true, probabilities, index_to_word, extra_probabilities=None, limit=6):
    if extra_probabilities and "simple_rnn" in extra_probabilities:
        rnn_scores = extra_probabilities["simple_rnn"]
        lstm_scores = extra_probabilities["lstm"]
        confident = [
            index
            for index in map(int, indices)
            if abs(float(rnn_scores[index]) - 0.5) > 0.2 and abs(float(lstm_scores[index]) - 0.5) > 0.2
        ]
        confident.sort(key=lambda index: -abs(float(rnn_scores[index]) - 0.5))
        chosen = confident[:limit]
    else:
        chosen = _diverse(indices, probabilities, sequences, index_to_word, limit=limit)
    rows = []
    for index in chosen:
        text = decode_sequence(sequences[index], index_to_word)
        probability = float(probabilities[index])
        row = {
            "index": int(index),
            "true_label": int(y_true[index]),
            "true_label_ru": "положительный" if y_true[index] == 1 else "отрицательный",
            "probability_positive": probability,
            "tokens": int(np.count_nonzero(sequences[index])),
            "text": text[:900],
            "note": _note(text, int(y_true[index]), probability),
        }
        if extra_probabilities:
            row["probabilities"] = {
                name: float(values[index]) for name, values in extra_probabilities.items()
            }
            row["note"] = _disagreement_note(
                text,
                int(y_true[index]),
                row["probabilities"].get("simple_rnn", probability),
                row["probabilities"].get("lstm", probability),
            )
        rows.append(row)
    return rows


def _diverse(indices, probabilities, sequences, index_to_word, limit=6) -> list[int]:
    indices = list(map(int, indices))
    if not indices:
        return []
    chosen: list[int] = []

    def take(pool):
        for index in pool:
            if index not in chosen:
                chosen.append(index)
                return

    by_confidence = sorted(indices, key=lambda index: -abs(float(probabilities[index]) - 0.5))
    for index in by_confidence[:3]:
        take([index])

    by_margin = sorted(indices, key=lambda index: abs(float(probabilities[index]) - 0.5))
    for index in by_margin:
        if abs(float(probabilities[index]) - 0.5) > 0.12:
            break
        take([index])
        if sum(abs(float(probabilities[item]) - 0.5) < 0.12 for item in chosen) >= 2:
            break

    def has_negation(index: int) -> bool:
        text = decode_sequence(sequences[index], index_to_word).lower()
        return (" not " in f" {text} ") or ("n't" in text) or (" never " in f" {text} ")

    for index in by_confidence:
        if has_negation(index):
            take([index])
            break

    for index in by_confidence:
        if len(chosen) >= limit:
            break
        take([index])
    return chosen[:limit]


def _disagreement_note(text: str, true_label: int, rnn_probability: float, lstm_probability: float) -> str:
    rnn_positive = rnn_probability >= 0.5
    lstm_positive = lstm_probability >= 0.5
    if abs(rnn_probability - 0.5) > 0.35 and abs(lstm_probability - 0.5) > 0.35:
        opening = (
            f"Обе сети уверены и смотрят в разные стороны: SimpleRNN {rnn_probability:.2f}, "
            f"LSTM {lstm_probability:.2f}."
        )
    elif abs(lstm_probability - 0.5) < 0.08:
        opening = (
            f"LSTM лишь чуть перешла порог ({lstm_probability:.2f}), "
            f"SimpleRNN осталась по другую сторону ({rnn_probability:.2f})."
        )
    else:
        opening = (
            f"LSTM отвечает верно с вероятностью {lstm_probability:.2f}, "
            f"SimpleRNN — {rnn_probability:.2f}."
        )
    detail = _note(text, true_label, rnn_probability)
    # Заметка про «ошибку» относится к SimpleRNN: подсовываем её вероятность.
    detail = detail.replace("Ошибка уверенная: вероятность далеко от порога. ", "")
    detail = detail.replace("Вероятность рядом с порогом 0.5, решение неустойчивое. ", "")
    return f"{opening} {detail}".strip()


def _note(text: str, true_label: int, probability: float) -> str:
    lowered = f" {text.lower()} "
    notes: list[str] = []
    margin = abs(probability - 0.5)
    if margin < 0.08:
        notes.append("Вероятность рядом с порогом 0.5, решение неустойчивое.")
    elif margin > 0.4:
        notes.append("Ошибка уверенная: вероятность далеко от порога.")

    positive_words = (" great ", " excellent ", " love ", " wonderful ", " amazing ", " best ", " good ", " brilliant ")
    negative_words = (" bad ", " worst ", " terrible ", " awful ", " boring ", " waste ", " poor ", " dull ")
    has_positive = any(word in lowered for word in positive_words)
    has_negative = any(word in lowered for word in negative_words)
    predicted_positive = probability >= 0.5

    if true_label == 0 and predicted_positive and has_positive:
        notes.append(
            "В отрицательном отзыве есть положительные слова. Так выглядит сарказм, "
            "пересказ чужого восторга или контраст «начало хорошее, конец нет»."
        )
    if true_label == 1 and not predicted_positive and has_negative:
        notes.append(
            "В положительном отзыве есть отрицательная лексика: оговорка, сравнение "
            "с плохим фильмом или мрачный сюжет, который модель принимает за оценку."
        )
    if " not " in lowered or "n't" in lowered or " never " in lowered:
        notes.append(
            "В тексте есть отрицание. Частица и слово, к которому она относится, "
            "могут стоять далеко друг от друга."
        )

    token_count = len(text.split())
    if token_count < 35:
        notes.append("Отзыв короткий, модели не на что опереться кроме пары оценочных слов.")
    elif token_count > 170:
        notes.append("Отзыв длинный: начало обрезано до maxlen, сеть видит только хвост.")
    if not notes:
        notes.append("Оценка в отзыве неявная или смешанная, локальных слов-маркеров недостаточно.")
    return " ".join(notes)
