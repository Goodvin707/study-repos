"""Часть 1. CNN на CIFAR-10: базовая модель, оценка, улучшение."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import torch
from sklearn.metrics import classification_report

from lab.data import CLASS_NAMES_RU, load_cifar10, make_loader
from lab.models import build_model, count_parameters
from lab.plots import (
    plot_comparison,
    plot_confusion,
    plot_examples,
    plot_filters,
    plot_history,
    plot_recall,
    plot_test_bars,
)
from lab.train import EpochStats, evaluate, set_seed, train_model

ARTIFACTS = Path("artifacts")
CHECKPOINTS = ARTIFACTS / "checkpoints"

CONFIGS = {
    "baseline": {
        "title": "Базовая",
        "model": "baseline",
        "batch_size": 128,
        "lr": 1e-3,
        "augment": False,
        "cosine": False,
        "notes": (
            "3 свёртки (32-64-128), ReLU, MaxPool 2×2, Dropout 0.3, "
            "Dense 256, выход 10 логитов. Adam lr=1e-3, batch 128, без аугментации."
        ),
    },
    "architecture": {
        "title": "BN и глубина",
        "model": "improved",
        "batch_size": 128,
        "lr": 1e-3,
        "augment": False,
        "cosine": False,
        "notes": (
            "Та же схема обучения, что у базовой (Adam lr=1e-3, batch 128, без аугментации), "
            "но архитектура глубже: дополнительные свёртки, BatchNorm и более сильный Dropout. "
            "Так отделяется вклад архитектуры от вклада аугментации и расписания lr."
        ),
    },
    "improved": {
        "title": "Полная",
        "model": "improved",
        "batch_size": 64,
        "lr": 1e-3,
        "augment": True,
        "cosine": True,
        "notes": (
            "Архитектура «BN и глубина» плюс сразу три изменения обучения: "
            "аугментация (отражение и crop), косинусное затухание lr от 1e-3 до 1e-5 и batch 64."
        ),
    },
    "augmented": {
        "title": "Аугментация",
        "model": "improved",
        "batch_size": 128,
        "lr": 1e-3,
        "augment": True,
        "cosine": False,
        "notes": (
            "Та же архитектура и тот же Adam (lr=1e-3, batch 128), что у «BN и глубина», "
            "но с отражением и crop. Так аугментация не смешивается с расписанием lr и размером батча."
        ),
    },
}


def history_to_dicts(history: list[EpochStats]) -> list[dict]:
    return [row.__dict__.copy() for row in history]


def top_confusions(matrix: np.ndarray, limit: int = 8) -> list[dict]:
    pairs = []
    for i in range(matrix.shape[0]):
        for j in range(matrix.shape[1]):
            if i == j:
                continue
            pairs.append((int(matrix[i, j]), CLASS_NAMES_RU[i], CLASS_NAMES_RU[j], int(i), int(j)))
    pairs.sort(key=lambda item: item[0], reverse=True)
    return [
        {"count": count, "true": true, "pred": pred, "true_index": ti, "pred_index": pi}
        for count, true, pred, ti, pi in pairs[:limit]
    ]


@torch.no_grad()
def predict_all(model: torch.nn.Module, images: torch.Tensor, batch_size: int = 256) -> np.ndarray:
    model.eval()
    chunks = []
    for start in range(0, images.shape[0], batch_size):
        logits = model(images[start : start + batch_size])
        chunks.append(logits.argmax(dim=1).cpu())
    return torch.cat(chunks).numpy()


def pick_indices(y_true: np.ndarray, y_pred: np.ndarray, seed: int = 0) -> tuple[np.ndarray, np.ndarray]:
    rng = np.random.default_rng(seed)
    correct = np.flatnonzero(y_true == y_pred)
    wrong = np.flatnonzero(y_true != y_pred)
    correct_pick = rng.choice(correct, size=min(10, correct.size), replace=False)
    wrong_pick = rng.choice(wrong, size=min(10, wrong.size), replace=False) if wrong.size else correct_pick[:0]
    mixed = np.concatenate([correct_pick[:10], wrong_pick[:10]])
    return mixed, wrong_pick


def run_config(name: str, split, epochs: int, seed: int, max_batches: int | None) -> dict:
    cfg = CONFIGS[name]
    set_seed(seed)
    model = build_model(cfg["model"])
    initial_first = model.features[0].weight.detach().cpu().clone()
    params = count_parameters(model)
    print(f"\n=== {cfg['title']} | параметров: {params} ===", flush=True)

    train_loader = make_loader(split.train_x, split.train_y, cfg["batch_size"], shuffle=True, seed=seed)
    val_loader = make_loader(split.val_x, split.val_y, 256, shuffle=False, seed=seed)
    test_loader = make_loader(split.test_x, split.test_y, 256, shuffle=False, seed=seed)

    trained = train_model(
        model,
        train_loader,
        val_loader,
        epochs=epochs,
        lr=cfg["lr"],
        augment=cfg["augment"],
        cosine=cfg["cosine"],
        max_batches=max_batches,
        log_prefix=f"[{name}] ",
    )
    if max_batches is not None:
        return {"name": name, "bench_seconds": trained.history[-1].seconds, "parameters": params}

    assert trained.best_state is not None
    last_state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}
    model.load_state_dict(trained.best_state)

    val_loss, val_acc = evaluate(model, val_loader)
    test_loss, test_acc = evaluate(model, test_loader)
    model.load_state_dict(last_state)
    last_test_loss, last_test_acc = evaluate(model, test_loader)
    model.load_state_dict(trained.best_state)

    y_true = split.test_y.numpy()
    y_pred = predict_all(model, split.test_x)
    matrix = plot_confusion(
        y_true,
        y_pred,
        f"{cfg['title']}: матрица ошибок на тесте",
        ARTIFACTS / f"{name}_confusion.png",
    )
    plot_recall(matrix, f"{cfg['title']}: полнота по классам", ARTIFACTS / f"{name}_recall.png")
    plot_history(trained.history, cfg["title"], ARTIFACTS / f"{name}_curves.png")
    mixed, wrong = pick_indices(y_true, y_pred)
    plot_examples(
        split.test_x,
        y_true,
        y_pred,
        mixed,
        f"{cfg['title']}: примеры (зелёный — верно, красный — ошибка)",
        ARTIFACTS / f"{name}_examples.png",
    )
    if wrong.size:
        plot_examples(
            split.test_x,
            y_true,
            y_pred,
            wrong[:10],
            f"{cfg['title']}: характерные ошибки",
            ARTIFACTS / f"{name}_mistakes.png",
        )
    plot_filters(
        initial_first,
        f"{cfg['title']}: фильтры первого слоя до обучения",
        ARTIFACTS / f"{name}_filters_init.png",
    )
    plot_filters(
        model.features[0].weight.detach().cpu(),
        f"{cfg['title']}: фильтры первого свёрточного слоя после обучения",
        ARTIFACTS / f"{name}_filters.png",
    )

    report = classification_report(
        y_true,
        y_pred,
        target_names=CLASS_NAMES_RU,
        digits=3,
        zero_division=0,
    )
    (ARTIFACTS / f"{name}_classification_report.txt").write_text(report, encoding="utf-8")
    CHECKPOINTS.mkdir(parents=True, exist_ok=True)
    torch.save(trained.best_state, CHECKPOINTS / f"{name}.pt")

    support = matrix.sum(axis=1).clip(min=1)
    recall = (np.diag(matrix) / support).tolist()
    payload = {
        "name": name,
        "title": cfg["title"],
        "notes": cfg["notes"],
        "parameters": params,
        "epochs": epochs,
        "batch_size": cfg["batch_size"],
        "lr": cfg["lr"],
        "augment": cfg["augment"],
        "cosine": cfg["cosine"],
        "best_epoch": trained.best_epoch,
        "best_val_acc": trained.best_val_acc,
        "selected_val_loss": val_loss,
        "selected_val_acc": val_acc,
        "test_loss": test_loss,
        "test_acc": test_acc,
        "last_test_loss": last_test_loss,
        "last_test_acc": last_test_acc,
        "recall_per_class": {CLASS_NAMES_RU[i]: recall[i] for i in range(10)},
        "top_confusions": top_confusions(matrix),
        "history": history_to_dicts(trained.history),
        "confusion_matrix": matrix.tolist(),
    }
    (ARTIFACTS / f"{name}_metrics.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(
        f"[{name}] тест (лучшая по val, эпоха {trained.best_epoch}): "
        f"acc={test_acc:.4f} loss={test_loss:.4f}",
        flush=True,
    )
    return payload


def main() -> None:
    parser = argparse.ArgumentParser(description="Часть 1 лабораторной: CNN на CIFAR-10")
    parser.add_argument("--epochs", type=int, default=20)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--bench", action="store_true", help="Прогон нескольких батчей для оценки времени")
    parser.add_argument("--only", choices=tuple(CONFIGS), default=None)
    args = parser.parse_args()

    torch.set_num_threads(4)
    ARTIFACTS.mkdir(parents=True, exist_ok=True)
    print("Загрузка CIFAR-10 и нормировка в [0, 1]...", flush=True)
    split = load_cifar10(seed=args.seed)
    print(
        f"train {tuple(split.train_x.shape)} val {tuple(split.val_x.shape)} "
        f"test {tuple(split.test_x.shape)} "
        f"диапазон [{float(split.train_x.min()):.3f}, {float(split.train_x.max()):.3f}]",
        flush=True,
    )

    names = [args.only] if args.only else list(CONFIGS)
    results = []
    for name in names:
        results.append(
            run_config(
                name,
                split,
                epochs=1 if args.bench else args.epochs,
                seed=args.seed,
                max_batches=30 if args.bench else None,
            )
        )

    if args.bench:
        for row in results:
            print(f"bench {row['name']}: {row['bench_seconds']:.2f} с на 30 батчей, params={row['parameters']}")
        return

    if args.only and (ARTIFACTS / "part1_summary.json").exists():
        previous = json.loads((ARTIFACTS / "part1_summary.json").read_text(encoding="utf-8"))
        by_name = {item["name"]: item for item in previous.get("models", [])}
        for row in results:
            by_name[row["name"]] = row
        results = [by_name[name] for name in CONFIGS if name in by_name]

    histories = {}
    scores = {}
    for row in results:
        history = [EpochStats(**item) for item in row["history"]]
        histories[row["title"]] = history
        scores[row["title"]] = row["test_acc"]
    if len(histories) > 1:
        plot_comparison(histories, ARTIFACTS / "comparison_curves.png")
        plot_test_bars(scores, ARTIFACTS / "comparison_test.png")

    summary = {
        "dataset": "CIFAR-10",
        "normalization": "[0, 1]",
        "labels": "one-hot, 10 классов",
        "loss": "categorical_crossentropy (log_softmax)",
        "optimizer": "Adam",
        "val_size": 5000,
        "seed": args.seed,
        "epochs": args.epochs,
        "models": results,
    }
    (ARTIFACTS / "part1_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print("Часть 1 готова. Сводка: artifacts/part1_summary.json", flush=True)


if __name__ == "__main__":
    main()
