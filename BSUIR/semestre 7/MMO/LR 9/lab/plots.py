"""Рисунки лабораторной: кривые обучения, сравнение метрик, затухание градиента."""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib import font_manager

ARCH_COLOR = {
    "rnn": "#b45309",
    "lstm": "#1d4ed8",
    "gru": "#047857",
}

ARCH_LABEL = {
    "rnn": "SimpleRNN",
    "lstm": "LSTM",
    "gru": "GRU",
}


def _setup() -> None:
    dejavu = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    if Path(dejavu).exists():
        font_manager.fontManager.addfont(dejavu)
        plt.rcParams["font.family"] = "DejaVu Sans"
    plt.rcParams.update(
        {
            "figure.facecolor": "white",
            "axes.facecolor": "#fbfaf7",
            "axes.edgecolor": "#d6d3d1",
            "axes.labelcolor": "#1c1917",
            "xtick.color": "#44403c",
            "ytick.color": "#44403c",
            "text.color": "#1c1917",
            "axes.titleweight": "regular",
            "axes.titlesize": 13,
            "axes.labelsize": 11,
            "grid.color": "#e7e5e4",
            "grid.linewidth": 0.8,
            "axes.grid": True,
            "axes.axisbelow": True,
        }
    )


def _save(fig, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(path, dpi=140)
    plt.close(fig)


def _epochs(history: dict) -> np.ndarray:
    return np.arange(1, len(history["loss"]) + 1)


def plot_architecture_curves(experiments: list[dict], path: Path) -> None:
    _setup()
    wanted = [item for item in experiments if item["name"] in {"simple_rnn", "lstm", "gru"}]
    fig, axes = plt.subplots(1, 2, figsize=(11.2, 4.4))
    for item in wanted:
        epochs = _epochs(item["history"])
        color = ARCH_COLOR[item["arch"]]
        label = ARCH_LABEL[item["arch"]]
        axes[0].plot(epochs, item["history"]["loss"], color=color, label=f"{label}, обучение")
        axes[0].plot(
            epochs,
            item["history"]["val_loss"],
            color=color,
            linestyle="--",
            label=f"{label}, валидация",
        )
        axes[1].plot(epochs, item["history"]["accuracy"], color=color, label=f"{label}, обучение")
        axes[1].plot(
            epochs,
            item["history"]["val_accuracy"],
            color=color,
            linestyle="--",
            label=f"{label}, валидация",
        )
    axes[0].set_title("Функция потерь")
    axes[0].set_xlabel("Эпоха")
    axes[0].set_ylabel("Binary cross-entropy")
    axes[1].set_title("Доля верных ответов")
    axes[1].set_xlabel("Эпоха")
    axes[1].set_ylabel("Accuracy")
    for axis in axes:
        axis.set_xticks(_epochs(wanted[0]["history"]))
        axis.legend(fontsize=8, frameon=False)
    fig.suptitle("SimpleRNN, LSTM и GRU при одинаковых гиперпараметрах", fontsize=14)
    _save(fig, path)


def plot_metric_bars(experiments: list[dict], path: Path) -> None:
    _setup()
    names = [item["name"] for item in experiments]
    metrics = [
        ("accuracy", "Accuracy"),
        ("precision", "Precision"),
        ("recall", "Recall"),
        ("f1", "F1"),
    ]
    x = np.arange(len(names))
    width = 0.18
    fig, axis = plt.subplots(figsize=(12.5, 4.8))
    colors = ["#44403c", "#1d4ed8", "#b45309", "#047857"]
    for index, (key, label) in enumerate(metrics):
        values = [item["test"][key] for item in experiments]
        axis.bar(x + (index - 1.5) * width, values, width=width, label=label, color=colors[index])
    axis.set_xticks(x, names, rotation=28, ha="right")
    axis.set_ylim(0, 1)
    axis.set_ylabel("Значение на тесте")
    axis.set_title("Тестовые метрики всех конфигураций")
    axis.legend(ncol=4, frameon=False, fontsize=9)
    _save(fig, path)


def plot_confusion(experiments: list[dict], path: Path) -> None:
    _setup()
    wanted = [item for item in experiments if item["name"] in {"simple_rnn", "lstm", "gru"}]
    fig, axes = plt.subplots(1, len(wanted), figsize=(4.1 * len(wanted), 3.8))
    if len(wanted) == 1:
        axes = [axes]
    for axis, item in zip(axes, wanted):
        matrix = np.asarray(item["test"]["confusion_matrix"], dtype=float)
        axis.imshow(matrix, cmap="Blues")
        axis.set_xticks([0, 1], ["негатив", "позитив"])
        axis.set_yticks([0, 1], ["негатив", "позитив"])
        axis.set_xlabel("Предсказание")
        axis.set_ylabel("Истина")
        axis.set_title(ARCH_LABEL[item["arch"]])
        axis.grid(False)
        for row in range(2):
            for column in range(2):
                value = int(matrix[row, column])
                color = "white" if value > matrix.max() / 2 else "#1c1917"
                axis.text(column, row, f"{value}", ha="center", va="center", color=color, fontsize=12)
    fig.suptitle("Матрицы ошибок на тестовой выборке", fontsize=14)
    _save(fig, path)


def plot_sequence_length(experiments: list[dict], path: Path) -> None:
    _setup()
    fig, axis = plt.subplots(figsize=(7.2, 4.3))
    for arch, marker in (("rnn", "o"), ("lstm", "s")):
        points = []
        for item in experiments:
            if item["arch"] != arch:
                continue
            if item["name"] not in {
                f"simple_rnn_len80" if arch == "rnn" else "lstm_len80",
                "simple_rnn" if arch == "rnn" else "lstm",
                f"simple_rnn_len400" if arch == "rnn" else "lstm_len400",
            }:
                continue
            points.append((item["params"]["maxlen"], item["test"]["f1"]))
        points.sort()
        if not points:
            continue
        xs, ys = zip(*points)
        axis.plot(xs, ys, marker=marker, color=ARCH_COLOR[arch], label=ARCH_LABEL[arch], linewidth=2)
    axis.set_xlabel("Длина последовательности (maxlen)")
    axis.set_ylabel("F1 на тесте")
    axis.set_title("Длина отзыва и качество")
    axis.set_xticks([80, 200, 400])
    axis.set_ylim(0.75, 0.90)
    axis.legend(frameon=False)
    _save(fig, path)


def plot_hyperparams(experiments: list[dict], path: Path) -> None:
    _setup()
    groups = [
        ("Эмбеддинг", ["lstm_emb16", "lstm", "lstm_emb128"], ["16", "64", "128"]),
        ("Learning rate", ["lstm_lr_1e4", "lstm"], ["1e-4", "1e-3"]),
        ("Batch size", ["lstm_bs64", "lstm", "lstm_bs256"], ["64", "128", "256"]),
    ]
    by_name = {item["name"]: item for item in experiments}
    fig, axes = plt.subplots(1, 3, figsize=(11.4, 4.0))
    for axis, (title, names, labels) in zip(axes, groups):
        present = [(label, by_name[name]) for label, name in zip(labels, names) if name in by_name]
        if not present:
            axis.set_visible(False)
            continue
        xs = np.arange(len(present))
        f1 = [item["test"]["f1"] for _, item in present]
        axis.bar(xs, f1, color="#1d4ed8")
        axis.set_xticks(xs, [label for label, _ in present])
        axis.set_ylim(0, 1)
        axis.set_title(title)
        axis.set_ylabel("F1" if axis is axes[0] else "")
        for x, value in zip(xs, f1):
            axis.text(x, value + 0.015, f"{value:.3f}", ha="center", va="bottom", fontsize=8)
    fig.suptitle("LSTM: размер эмбеддинга, шаг обучения, размер батча", fontsize=14)
    _save(fig, path)


def plot_initializer(experiments: list[dict], path: Path) -> None:
    _setup()
    by_name = {item["name"]: item for item in experiments}
    pair = [name for name in ("simple_rnn_glorot", "simple_rnn") if name in by_name]
    if len(pair) < 2:
        return
    fig, axis = plt.subplots(figsize=(6.4, 4.0))
    labels = ["Glorot", "Orthogonal"]
    values = [by_name[name]["test"]["f1"] for name in pair]
    colors = ["#a8a29e", "#b45309"]
    axis.bar(labels, values, color=colors)
    axis.set_ylim(0, 1)
    axis.set_ylabel("F1 на тесте")
    axis.set_title("Инициализация рекуррентной матрицы SimpleRNN")
    for x, value in enumerate(values):
        axis.text(x, value + 0.015, f"{value:.3f}", ha="center", fontsize=9)
    _save(fig, path)


def plot_vanishing(path: Path, steps: int = 80, seed: int = 0) -> dict:
    """Наглядная модель затухания, без обучения сети.

    У SimpleRNN градиент по времени — произведение производных tanh.
    У LSTM есть отдельный путь через forget gate: если ворота близки к 1,
    произведение остаётся большим даже на длинном горизонте.
    """
    _setup()
    rng = np.random.default_rng(seed)
    tanh_deriv = rng.uniform(0.15, 0.75, size=steps)
    vanilla = np.cumprod(tanh_deriv)
    forget_gate = np.full(steps, 0.95)
    lstm_path = np.cumprod(forget_gate)
    horizon = np.arange(1, steps + 1)

    fig, axis = plt.subplots(figsize=(7.4, 4.3))
    axis.plot(horizon, vanilla, color=ARCH_COLOR["rnn"], label="SimpleRNN: произведение tanh'")
    axis.plot(horizon, lstm_path, color=ARCH_COLOR["lstm"], label="Путь LSTM при f = 0.95")
    axis.set_yscale("log")
    axis.set_xlabel("Шагов назад по времени")
    axis.set_ylabel("Множитель градиента")
    axis.set_title("Почему градиент в простой RNN затухает")
    axis.legend(frameon=False)
    _save(fig, path)
    return {
        "steps": steps,
        "vanilla_at_end": float(vanilla[-1]),
        "lstm_path_at_end": float(lstm_path[-1]),
        "tanh_deriv_mean": float(tanh_deriv.mean()),
    }


def render_all(experiments: list[dict], plot_dir: Path) -> dict:
    plot_dir.mkdir(parents=True, exist_ok=True)
    plot_architecture_curves(experiments, plot_dir / "curves_architectures.png")
    plot_metric_bars(experiments, plot_dir / "metrics_bars.png")
    plot_confusion(experiments, plot_dir / "confusion.png")
    plot_sequence_length(experiments, plot_dir / "sequence_length.png")
    plot_hyperparams(experiments, plot_dir / "hyperparams.png")
    plot_initializer(experiments, plot_dir / "initializer.png")
    vanishing = plot_vanishing(plot_dir / "vanishing_gradient.png")
    return vanishing
