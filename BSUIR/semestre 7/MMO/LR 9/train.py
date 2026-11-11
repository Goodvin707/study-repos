"""Полный прогон лабораторной: данные, эксперименты, рисунки, отчёт.

Повторный запуск не переучивает уже сохранённые эксперименты.
Заново: python train.py --force
Короткий контур без отчёта для проверки кода: python train.py --smoke
"""

from __future__ import annotations

import argparse
import gc
import json
import os
import platform
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

os.environ.setdefault("KERAS_BACKEND", "tensorflow")
os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")
os.environ.setdefault("CUDA_VISIBLE_DEVICES", "")

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Обучение RNN/LSTM/GRU на IMDB")
    parser.add_argument("--only", nargs="*", default=None, help="Имена экспериментов")
    parser.add_argument("--epochs", type=int, default=None, help="Переопределить число эпох")
    parser.add_argument("--force", action="store_true", help="Пересчитать даже готовые эксперименты")
    parser.add_argument("--smoke", action="store_true", help="Короткий прогон на срезе данных")
    parser.add_argument("--output", type=Path, default=None)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    import numpy as np
    import tensorflow as tf

    tf.config.threading.set_intra_op_parallelism_threads(4)
    tf.config.threading.set_inter_op_parallelism_threads(1)

    import keras

    from lab.data import (
        dataset_stats,
        decode_sequence,
        invert_vocab,
        load_raw,
        load_vocab,
        pad_raw,
        save_vocab,
    )
    from lab.engine import train_and_evaluate
    from lab.errors import analyze_errors
    from lab.experiments import EPOCHS_DEFAULT, EXPERIMENTS, NUM_WORDS, SEED, VAL_FRACTION
    from lab.plots import render_all
    from lab.report import write_report

    output = args.output
    if output is None:
        output = Path("/tmp/lab-smoke") if args.smoke else ROOT / "outputs"
    output = output.resolve()
    model_dir = Path("/tmp/lab-smoke-models") if args.smoke else ROOT / "models"
    experiment_dir = output / "experiments"
    prob_dir = output / "probs"
    experiment_dir.mkdir(parents=True, exist_ok=True)
    prob_dir.mkdir(parents=True, exist_ok=True)
    model_dir.mkdir(parents=True, exist_ok=True)

    print("Загружаю IMDB…", flush=True)
    raw = load_raw(NUM_WORDS, seed=SEED, val_fraction=VAL_FRACTION, smoke=args.smoke)
    stats = dataset_stats(raw, NUM_WORDS)
    vocab = load_vocab(NUM_WORDS)
    save_vocab(model_dir / "vocab.json", vocab)
    index_to_word = invert_vocab(vocab)
    sample = decode_sequence(raw["x_train"][0][:80], index_to_word)
    print(
        f"Отзывов: train {stats['train']['count']}, val {stats['val']['count']}, test {stats['test']['count']}",
        flush=True,
    )
    print(f"Пример отзыва: {sample[:240]}", flush=True)

    selected = EXPERIMENTS
    if args.only:
        wanted = set(args.only)
        selected = [item for item in EXPERIMENTS if item["name"] in wanted]
        missing = wanted - {item["name"] for item in selected}
        if missing:
            raise SystemExit(f"Нет таких экспериментов: {', '.join(sorted(missing))}")
    if args.smoke and not args.only:
        selected = [item for item in selected if item["name"] in {"simple_rnn", "lstm", "gru"}]

    padded_cache: dict[int, dict] = {}
    results: list[dict] = []
    total_seconds = 0.0

    for index, source in enumerate(selected, start=1):
        config = dict(source)
        if args.epochs is not None:
            config["epochs"] = args.epochs
        elif args.smoke:
            config["epochs"] = 1
        else:
            config["epochs"] = int(config.get("epochs", EPOCHS_DEFAULT))

        result_path = experiment_dir / f"{config['name']}.json"
        prob_path = prob_dir / f"{config['name']}.npy"
        if result_path.exists() and prob_path.exists() and not args.force:
            print(f"[{index}/{len(selected)}] {config['name']}: уже есть, пропускаю", flush=True)
            results.append(json.loads(result_path.read_text(encoding="utf-8")))
            total_seconds += float(results[-1]["seconds"])
            continue

        maxlen = int(config["maxlen"])
        if maxlen not in padded_cache:
            padded_cache[maxlen] = pad_raw(raw, maxlen)
        print(
            f"[{index}/{len(selected)}] {config['name']}: {config['arch']}, "
            f"maxlen={maxlen}, emb={config['emb_dim']}, lr={config['learning_rate']}, "
            f"batch={config['batch_size']}, epochs={config['epochs']}",
            flush=True,
        )
        keras.backend.clear_session()
        model, result, probabilities = train_and_evaluate(
            config,
            padded_cache[maxlen],
            num_words=NUM_WORDS,
            seed=SEED,
        )
        result["finished_at"] = datetime.now(timezone.utc).isoformat()
        result_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        np.save(prob_path, probabilities.astype(np.float32))
        weights_dir = model_dir / "weights"
        weights_dir.mkdir(parents=True, exist_ok=True)
        model.save_weights(weights_dir / f"{config['name']}.weights.h5")
        test = result["test"]
        print(
            f"    тест F1 {test['f1']:.3f}, accuracy {test['accuracy']:.3f}, "
            f"val {result['best_val_accuracy']:.3f} на эпохе {result['best_epoch']}, "
            f"{result['seconds']:.1f} с",
            flush=True,
        )
        results.append(result)
        total_seconds += float(result["seconds"])
        del model
        gc.collect()

    if args.smoke:
        print("Smoke-прогон закончен, отчёт не собираю.", flush=True)
        return

    results.sort(key=lambda item: [source["name"] for source in EXPERIMENTS].index(item["name"]))
    best = max(results, key=lambda item: (item["best_val_accuracy"], item["test"]["f1"]))
    print(f"Лучшая по валидации: {best['name']}", flush=True)

    from lab.models import build_model

    keras.backend.clear_session()
    best_model = build_model(best["params"], num_words=NUM_WORDS)
    weights_path = model_dir / "weights" / f"{best['name']}.weights.h5"
    if not weights_path.exists():
        raise SystemExit(
            f"Нет весов {weights_path}. Запустите этот эксперимент ещё раз: "
            f"python train.py --force --only {best['name']}"
        )
    best_model.load_weights(weights_path)
    best_path = model_dir / "best.keras"
    best_model.save(best_path)
    print(f"Сохранил {best_path}", flush=True)
    del best_model
    gc.collect()

    def load_probs(name: str) -> np.ndarray:
        return np.load(prob_dir / f"{name}.npy")

    error_probs = load_probs(best["name"])
    rnn_probs = load_probs("simple_rnn") if (prob_dir / "simple_rnn.npy").exists() else None
    lstm_probs = load_probs("lstm") if (prob_dir / "lstm.npy").exists() else None
    error_sequences = pad_raw(raw, int(best["params"]["maxlen"]))["x_test"]
    errors = analyze_errors(
        error_sequences,
        raw["y_test"],
        error_probs,
        index_to_word,
        model_name=best["name"],
    )
    rnn_is_len200 = any(
        item["name"] == "simple_rnn" and int(item["params"]["maxlen"]) == 200 for item in results
    )
    lstm_is_len200 = any(
        item["name"] == "lstm" and int(item["params"]["maxlen"]) == 200 for item in results
    )
    if rnn_probs is not None and lstm_probs is not None and rnn_is_len200 and lstm_is_len200:
        disagreement_sequences = pad_raw(raw, 200)["x_test"]
        disagreement = analyze_errors(
            disagreement_sequences,
            raw["y_test"],
            lstm_probs,
            index_to_word,
            model_name="lstm",
            rnn_probabilities=rnn_probs,
            lstm_probabilities=lstm_probs,
        )
        errors["rnn_miss_lstm_hit"] = disagreement["rnn_miss_lstm_hit"]
        errors["counts"]["rnn_miss_lstm_hit"] = disagreement["counts"].get("rnn_miss_lstm_hit", 0)

    plot_dir = output / "plots"
    vanishing = render_all(results, plot_dir)

    summary = {
        "seed": SEED,
        "num_words": NUM_WORDS,
        "best_model": best["name"],
        "best_model_path": str(best_path.relative_to(ROOT)),
        "total_seconds": round(total_seconds, 2),
        "versions": {
            "python": platform.python_version(),
            "tensorflow": tf.__version__,
            "keras": keras.__version__,
            "numpy": np.__version__,
        },
        "data": stats,
        "sample_review": sample[:500],
        "experiments": results,
        "errors": errors,
        "vanishing": vanishing,
        "finished_at": datetime.now(timezone.utc).isoformat(),
    }
    (output / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    (output / "errors.json").write_text(
        json.dumps(errors, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    report_path = output / "REPORT.md"
    write_report(summary, report_path)
    (ROOT / "REPORT.md").write_text(report_path.read_text(encoding="utf-8"), encoding="utf-8")
    _write_metrics_csv(results, output / "metrics.csv")
    publish_web(output)
    print(f"Отчёт: {report_path}", flush=True)


def publish_web(output: Path) -> None:
    public = ROOT / "web" / "public" / "lab"
    plots = public / "plots"
    plots.mkdir(parents=True, exist_ok=True)
    for name in ("summary.json", "errors.json", "metrics.csv", "REPORT.md"):
        source = output / name
        if source.exists():
            shutil.copyfile(source, public / name)
    for plot in (output / "plots").glob("*.png"):
        shutil.copyfile(plot, plots / plot.name)


def _write_metrics_csv(results: list[dict], path: Path) -> None:
    header = [
        "name",
        "arch",
        "maxlen",
        "emb_dim",
        "units",
        "learning_rate",
        "batch_size",
        "best_epoch",
        "best_val_accuracy",
        "accuracy",
        "precision",
        "recall",
        "f1",
        "roc_auc",
        "loss",
        "seconds",
        "trainable_params",
    ]
    lines = [",".join(header)]
    for item in results:
        params = item["params"]
        test = item["test"]
        row = [
            item["name"],
            item["arch"],
            params["maxlen"],
            params["emb_dim"],
            params["units"],
            params["learning_rate"],
            params["batch_size"],
            item["best_epoch"],
            f"{item['best_val_accuracy']:.6f}",
            f"{test['accuracy']:.6f}",
            f"{test['precision']:.6f}",
            f"{test['recall']:.6f}",
            f"{test['f1']:.6f}",
            f"{test['roc_auc']:.6f}",
            f"{test['loss']:.6f}",
            f"{item['seconds']:.2f}",
            item["trainable_params"],
        ]
        lines.append(",".join(str(value) for value in row))
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
