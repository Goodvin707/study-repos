"""Рисунки лабораторной: кривые, матрица ошибок, примеры, фильтры."""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import torch
from sklearn.metrics import confusion_matrix

from lab.data import CLASS_NAMES_RU
from lab.train import EpochStats

plt.rcParams.update(
    {
        "figure.facecolor": "white",
        "axes.facecolor": "white",
        "font.size": 11,
        "axes.titlesize": 13,
        "axes.labelsize": 11,
        "figure.dpi": 140,
        "savefig.dpi": 140,
        "axes.grid": False,
    }
)


def _save(fig: plt.Figure, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)


def plot_history(history: list[EpochStats], title: str, path: Path) -> None:
    epochs = [row.epoch for row in history]
    fig, axes = plt.subplots(1, 2, figsize=(10.5, 4.2))
    axes[0].plot(epochs, [row.train_loss for row in history], marker="o", label="обучение")
    axes[0].plot(epochs, [row.val_loss for row in history], marker="o", label="валидация")
    axes[0].set_title("Функция потерь")
    axes[0].set_xlabel("Эпоха")
    axes[0].set_ylabel("Categorical cross-entropy")
    axes[0].legend()
    axes[0].grid(True, alpha=0.3)

    axes[1].plot(epochs, [row.train_acc for row in history], marker="o", label="обучение")
    axes[1].plot(epochs, [row.val_acc for row in history], marker="o", label="валидация")
    axes[1].set_title("Точность")
    axes[1].set_xlabel("Эпоха")
    axes[1].set_ylabel("Доля верных ответов")
    axes[1].set_ylim(0, 1)
    axes[1].legend()
    axes[1].grid(True, alpha=0.3)
    fig.suptitle(title)
    _save(fig, path)


def plot_comparison(histories: dict[str, list[EpochStats]], path: Path) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(10.5, 4.2))
    for name, history in histories.items():
        epochs = [row.epoch for row in history]
        axes[0].plot(epochs, [row.val_loss for row in history], marker="o", label=name)
        axes[1].plot(epochs, [row.val_acc for row in history], marker="o", label=name)
    axes[0].set_title("Валидационная потеря")
    axes[0].set_xlabel("Эпоха")
    axes[0].grid(True, alpha=0.3)
    axes[0].legend()
    axes[1].set_title("Валидационная точность")
    axes[1].set_xlabel("Эпоха")
    axes[1].set_ylim(0, 1)
    axes[1].grid(True, alpha=0.3)
    axes[1].legend()
    fig.suptitle("Сравнение моделей на валидации")
    _save(fig, path)


def plot_confusion(y_true: np.ndarray, y_pred: np.ndarray, title: str, path: Path) -> np.ndarray:
    matrix = confusion_matrix(y_true, y_pred, labels=list(range(10)))
    fig, ax = plt.subplots(figsize=(8.4, 7.2))
    image = ax.imshow(matrix, cmap="Blues")
    fig.colorbar(image, ax=ax, fraction=0.046, pad=0.04)
    ax.set_xticks(range(10), CLASS_NAMES_RU, rotation=45, ha="right")
    ax.set_yticks(range(10), CLASS_NAMES_RU)
    ax.set_xlabel("Предсказание")
    ax.set_ylabel("Истинный класс")
    ax.set_title(title)
    threshold = matrix.max() / 2 if matrix.max() else 0
    for i in range(10):
        for j in range(10):
            value = int(matrix[i, j])
            ax.text(
                j,
                i,
                str(value),
                ha="center",
                va="center",
                color="white" if value > threshold else "#1a1a1a",
                fontsize=8,
            )
    _save(fig, path)
    return matrix


def plot_recall(matrix: np.ndarray, title: str, path: Path) -> None:
    support = matrix.sum(axis=1).clip(min=1)
    recall = np.diag(matrix) / support
    order = np.argsort(recall)
    fig, ax = plt.subplots(figsize=(8.2, 4.6))
    labels = [CLASS_NAMES_RU[i] for i in order]
    colors = ["#b45309" if recall[i] < 0.6 else "#1d4ed8" for i in order]
    ax.barh(labels, recall[order], color=colors)
    ax.set_xlim(0, 1)
    ax.set_xlabel("Полнота (recall)")
    ax.set_title(title)
    ax.grid(True, axis="x", alpha=0.3)
    _save(fig, path)


def _to_hwc(image: torch.Tensor) -> np.ndarray:
    return image.detach().cpu().permute(1, 2, 0).numpy().clip(0, 1)


def plot_examples(
    images: torch.Tensor,
    y_true: np.ndarray,
    y_pred: np.ndarray,
    indices: np.ndarray,
    title: str,
    path: Path,
) -> None:
    count = len(indices)
    cols = 5
    rows = int(np.ceil(count / cols))
    fig, axes = plt.subplots(rows, cols, figsize=(cols * 2.15, rows * 2.45))
    axes = np.atleast_2d(axes)
    for pos, ax in enumerate(axes.ravel()):
        ax.axis("off")
        if pos >= count:
            continue
        index = int(indices[pos])
        ax.imshow(_to_hwc(images[index]))
        ok = y_true[index] == y_pred[index]
        true_name = CLASS_NAMES_RU[int(y_true[index])]
        pred_name = CLASS_NAMES_RU[int(y_pred[index])]
        ax.set_title(
            f"истина: {true_name}\nпрогноз: {pred_name}",
            color="#166534" if ok else "#b91c1c",
            fontsize=8,
            loc="left",
        )
    fig.suptitle(title)
    _save(fig, path)


def _filter_rgb(kernel: torch.Tensor) -> np.ndarray:
    # kernel: (3, 3, 3) — входные каналы, высота, ширина
    array = kernel.detach().cpu().permute(1, 2, 0).numpy()
    lo = array.min()
    hi = array.max()
    return (array - lo) / (hi - lo + 1e-8)


def plot_filters(weight: torch.Tensor, title: str, path: Path) -> None:
    # weight: (out_channels, 3, k, k)
    count = weight.shape[0]
    cols = 8
    rows = int(np.ceil(count / cols))
    fig, axes = plt.subplots(rows, cols, figsize=(cols * 1.15, rows * 1.35))
    axes = np.atleast_2d(axes)
    for pos, ax in enumerate(axes.ravel()):
        ax.axis("off")
        if pos >= count:
            continue
        ax.imshow(_filter_rgb(weight[pos]), interpolation="nearest")
        ax.set_title(str(pos), fontsize=7)
    fig.suptitle(title)
    _save(fig, path)


def plot_test_bars(scores: dict[str, float], path: Path) -> None:
    fig, ax = plt.subplots(figsize=(7.8, 4.4))
    names = list(scores)
    values = [scores[name] for name in names]
    palette = ["#64748b", "#0f766e", "#1d4ed8", "#b45309"]
    bars = ax.bar(names, values, color=palette[: len(names)])
    ax.set_ylim(0, 1)
    ax.set_ylabel("Точность на тесте")
    ax.set_title("Итог на отложенном тесте CIFAR-10")
    for bar, value in zip(bars, values):
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            value + 0.02,
            f"{value:.3f}",
            ha="center",
            va="bottom",
        )
    ax.grid(True, axis="y", alpha=0.3)
    _save(fig, path)
