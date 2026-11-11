"""Часть 2. Свои AdamW и AMSGrad против Adam на 50 итерациях.

Два опыта:
1) Гладкая квадратичная функция двух весов — траектории на линиях уровня,
   как в лекционном примере.
2) Тот же первый мини-батч CIFAR-10, 50 шагов трёх оптимизаторов
   на копиях одной CNN: как меняются конкретные веса первого слоя.
Плюс отдельный показ механизма AMSGrad: один большой градиент и
дальше затухание второго момента (beta2 специально меньше 0.999,
иначе за 50 шагов v почти не забывается).
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import torch

from lab.data import load_cifar10
from lab.loss import categorical_crossentropy, to_one_hot
from lab.models import BaselineCNN
from lab.optimizers import ManualAMSGrad, ManualAdam, ManualAdamW, NumpyAMSGrad, NumpyAdam, NumpyAdamW
from lab.plots import _save
from lab.train import set_seed

ARTIFACTS = Path("artifacts")

COLORS = {
    "Adam": "#64748b",
    "AdamW": "#1d4ed8",
    "AMSGrad": "#b45309",
}


def quadratic_grad(w: np.ndarray, target: np.ndarray, hessian_diag: np.ndarray) -> np.ndarray:
    return hessian_diag * (w - target)


def run_quadratic(steps: int = 50) -> dict:
    target = np.array([2.0, -1.5], dtype=np.float64)
    # Ось w0 жёстче w1. λ подобран так, чтобы за 50 шагов было видно:
    # coupled decay почти не сдвигает жёсткую ось, decoupled тянет оба веса к нулю.
    hessian = np.array([6.0, 1.0], dtype=np.float64)
    start = np.array([-2.0, 2.2], dtype=np.float64)
    lr = 0.15
    betas = (0.9, 0.95)
    wd = 0.8

    specs = {
        "Adam": NumpyAdam([start.copy()], lr=lr, betas=betas, weight_decay=wd),
        "AdamW": NumpyAdamW([start.copy()], lr=lr, betas=betas, weight_decay=wd),
        "AMSGrad": NumpyAMSGrad([start.copy()], lr=lr, betas=betas, weight_decay=wd),
    }
    # Один и тот же λ у всех трёх. Разница Adam/AdamW — куда добавляется затухание
    # весов. Разница Adam/AMSGrad — берётся ли в знаменателе текущий v или v_max.

    paths = {name: [opt.params[0].copy()] for name, opt in specs.items()}
    losses = {name: [] for name in specs}
    for _ in range(steps):
        for name, opt in specs.items():
            w = opt.params[0]
            diff = w - target
            loss = 0.5 * float(np.sum(hessian * diff * diff))
            losses[name].append(loss)
            grad = quadratic_grad(w, target, hessian)
            opt.step([grad])
            paths[name].append(w.copy())

    return {
        "target": target,
        "hessian": hessian,
        "lr": lr,
        "betas": betas,
        "weight_decay_adam_family": wd,
        "paths": {name: np.stack(rows) for name, rows in paths.items()},
        "losses": losses,
    }


def run_spike(steps: int = 50) -> dict:
    """Один всплеск градиента на 8-м шаге. beta2=0.8, чтобы v успело забыться за 50 шагов."""
    start = np.array([1.5, -1.0], dtype=np.float64)
    target = np.array([0.0, 0.0], dtype=np.float64)
    lr = 0.15
    betas = (0.9, 0.8)
    spike_at = 8
    spike = np.array([25.0, -18.0], dtype=np.float64)

    specs = {
        "Adam": NumpyAdam([start.copy()], lr=lr, betas=betas, weight_decay=0.0),
        "AMSGrad": NumpyAMSGrad([start.copy()], lr=lr, betas=betas, weight_decay=0.0),
    }
    paths = {name: [opt.params[0].copy()] for name, opt in specs.items()}
    effective = {name: [] for name in specs}
    second_moment = {name: [] for name in specs}
    for t in range(1, steps + 1):
        for name, opt in specs.items():
            grad = opt.params[0] - target
            if t == spike_at:
                grad = grad + spike
            opt.step([grad])
            paths[name].append(opt.params[0].copy())
            bc2 = 1.0 - opt.beta2**opt.t
            if isinstance(opt, NumpyAMSGrad):
                v_used = opt.v_max[0]
            else:
                v_used = opt.v[0]
            vhat = v_used / bc2
            effective[name].append(float(opt.lr / (np.sqrt(vhat[0]) + opt.eps)))
            second_moment[name].append(float(v_used[0]))
    return {
        "spike_at": spike_at,
        "betas": betas,
        "lr": lr,
        "paths": {name: np.stack(rows) for name, rows in paths.items()},
        "effective_step": effective,
        "second_moment_w0": second_moment,
    }


def run_network(steps: int = 50, seed: int = 0) -> dict:
    set_seed(seed)
    split = load_cifar10(seed=42)
    images = split.train_x[:128]
    labels = split.train_y[:128]
    one_hot = to_one_hot(labels)

    base = BaselineCNN()
    initial = {k: v.detach().cpu().clone() for k, v in base.state_dict().items()}
    models = {}
    optimizers = {}
    constructors = {
        "Adam": lambda params: ManualAdam(params, lr=1e-3, weight_decay=1e-2),
        "AdamW": lambda params: ManualAdamW(params, lr=1e-3, weight_decay=1e-2),
        "AMSGrad": lambda params: ManualAMSGrad(params, lr=1e-3, weight_decay=1e-2),
    }
    for name, ctor in constructors.items():
        model = BaselineCNN()
        model.load_state_dict(initial)
        models[name] = model
        optimizers[name] = ctor(model.parameters())

    watched_index = (0, 0, 1, 1)  # один скалярный вес первой свёртки: фильтр 0, канал R, центр
    series = {
        name: {
            "loss": [],
            "distance": [],
            "weight": [],
            "conv_norm": [],
        }
        for name in models
    }

    init_conv = initial["features.0.weight"]
    with torch.no_grad():
        init_vector = torch.cat([p.reshape(-1) for p in base.parameters()])

    for _ in range(steps):
        for name, model in models.items():
            optimizers[name].zero_grad(set_to_none=True)
            logits = model(images)
            loss = categorical_crossentropy(logits, one_hot)
            loss.backward()
            optimizers[name].step()
            weight = model.features[0].weight
            vector = torch.cat([p.detach().reshape(-1) for p in model.parameters()])
            series[name]["loss"].append(float(loss.detach()))
            series[name]["distance"].append(float(torch.norm(vector - init_vector)))
            series[name]["weight"].append(float(weight[watched_index].detach()))
            series[name]["conv_norm"].append(float(torch.norm(weight.detach() - init_conv)))

    return {
        "steps": steps,
        "batch": 128,
        "lr": 1e-3,
        "weight_decay": {"Adam": 1e-2, "AdamW": 1e-2, "AMSGrad": 1e-2},
        "watched_weight": "features.0.weight[0, 0, 1, 1]",
        "initial_watched": float(init_conv[watched_index]),
        "series": series,
    }


def plot_quadratic(result: dict, path: Path) -> None:
    target = result["target"]
    hessian = result["hessian"]
    xs = np.linspace(-3.2, 3.4, 280)
    ys = np.linspace(-3.2, 3.2, 280)
    grid_x, grid_y = np.meshgrid(xs, ys)
    loss = 0.5 * (
        hessian[0] * (grid_x - target[0]) ** 2 + hessian[1] * (grid_y - target[1]) ** 2
    )
    fig, ax = plt.subplots(figsize=(7.2, 6.2))
    log_loss = np.log10(loss + 1e-6)
    ax.contour(grid_x, grid_y, log_loss, levels=16, cmap="Greys", linewidths=0.8)
    for name, path_xy in result["paths"].items():
        ax.plot(path_xy[:, 0], path_xy[:, 1], marker="o", markersize=3.5, label=name, color=COLORS[name])
        ax.scatter(path_xy[0, 0], path_xy[0, 1], color=COLORS[name], s=28, zorder=3)
        ax.scatter(path_xy[-1, 0], path_xy[-1, 1], color=COLORS[name], s=42, marker="s", zorder=3)
    ax.scatter([target[0]], [target[1]], color="#166534", marker="*", s=140, label="минимум", zorder=4)
    ax.set_xlabel("вес w0")
    ax.set_ylabel("вес w1")
    ax.set_title("50 шагов на квадратичной функции\nквадрат — конец траектории")
    ax.legend()
    ax.set_aspect("equal", adjustable="box")
    _save(fig, path)


def plot_losses(losses: dict[str, list[float]], title: str, path: Path, ylabel: str) -> None:
    fig, ax = plt.subplots(figsize=(7.4, 4.3))
    for name, values in losses.items():
        ax.plot(range(1, len(values) + 1), values, label=name, color=COLORS.get(name, None))
    ax.set_xlabel("Итерация")
    ax.set_ylabel(ylabel)
    ax.set_title(title)
    ax.grid(True, alpha=0.3)
    ax.legend()
    _save(fig, path)


def plot_weight_coords(paths: dict[str, np.ndarray], target: np.ndarray, path: Path) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(10.4, 4.2))
    for name, rows in paths.items():
        axes[0].plot(rows[:, 0], label=name, color=COLORS[name])
        axes[1].plot(rows[:, 1], label=name, color=COLORS[name])
    axes[0].axhline(target[0], color="#166534", linestyle="--", linewidth=1, label="оптимум w0")
    axes[1].axhline(target[1], color="#166534", linestyle="--", linewidth=1, label="оптимум w1")
    axes[0].set_title("Координата w0")
    axes[1].set_title("Координата w1")
    for ax in axes:
        ax.set_xlabel("Итерация")
        ax.set_ylabel("Значение веса")
        ax.grid(True, alpha=0.3)
        ax.legend(fontsize=8)
    fig.suptitle("Как менялись два веса за 50 итераций")
    _save(fig, path)


def plot_spike(result: dict, path: Path) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(10.6, 4.2))
    for name in ("Adam", "AMSGrad"):
        axes[0].plot(result["second_moment_w0"][name], label=name, color=COLORS[name])
        axes[1].plot(result["effective_step"][name], label=name, color=COLORS[name])
    for ax in axes:
        ax.axvline(result["spike_at"], color="#b91c1c", linestyle="--", linewidth=1, label="всплеск градиента")
        ax.set_xlabel("Итерация")
        ax.grid(True, alpha=0.3)
        ax.legend(fontsize=8)
    axes[0].set_title("Второй момент по w0 (у AMSGrad — максимум)")
    axes[0].set_ylabel("v")
    axes[1].set_title("Фактический шаг lr / (√v̂ + ε) по w0")
    axes[1].set_ylabel("масштаб шага")
    fig.suptitle("Почему AMSGrad не раздувает шаг после большого градиента")
    _save(fig, path)


def plot_network(result: dict, path_loss: Path, path_weights: Path) -> None:
    series = result["series"]
    plot_losses(
        {name: series[name]["loss"] for name in series},
        "Одна и та же CNN и один и тот же батч CIFAR-10, 50 шагов",
        path_loss,
        "categorical cross-entropy",
    )
    fig, axes = plt.subplots(1, 2, figsize=(10.6, 4.2))
    for name, row in series.items():
        axes[0].plot(row["weight"], label=name, color=COLORS[name])
        axes[1].plot(row["distance"], label=name, color=COLORS[name])
    axes[0].axhline(result["initial_watched"], color="#166534", linestyle="--", linewidth=1, label="старт")
    axes[0].set_title(f"Скалярный вес {result['watched_weight']}")
    axes[0].set_ylabel("значение")
    axes[1].set_title("‖θₜ − θ₀‖ по всем параметрам")
    axes[1].set_ylabel("евклидово расстояние")
    for ax in axes:
        ax.set_xlabel("Итерация")
        ax.grid(True, alpha=0.3)
        ax.legend(fontsize=8)
    fig.suptitle("Веса базовой CNN за 50 итераций")
    _save(fig, path_weights)


def snapshot_table(paths: dict[str, np.ndarray], iterations: tuple[int, ...] = (0, 10, 25, 50)) -> list[dict]:
    rows = []
    for name, path in paths.items():
        for step in iterations:
            w = path[step]
            rows.append({"optimizer": name, "iteration": step, "w0": float(w[0]), "w1": float(w[1])})
    return rows


def main() -> None:
    torch.set_num_threads(4)
    ARTIFACTS.mkdir(parents=True, exist_ok=True)
    print("Квадратичная траектория...", flush=True)
    quadratic = run_quadratic()
    plot_quadratic(quadratic, ARTIFACTS / "opt_trajectories.png")
    plot_losses(
        quadratic["losses"],
        "Потеря на квадратичной функции (без члена weight decay в самом графике потери)",
        ARTIFACTS / "opt_quadratic_loss.png",
        "0.5 (w − w*)ᵀ H (w − w*)",
    )
    plot_weight_coords(quadratic["paths"], quadratic["target"], ARTIFACTS / "opt_weight_coords.png")

    print("Всплеск градиента, Adam против AMSGrad...", flush=True)
    spike = run_spike()
    plot_spike(spike, ARTIFACTS / "opt_amsgrad_spike.png")

    print("50 шагов на CNN и батче CIFAR-10...", flush=True)
    network = run_network()
    plot_network(network, ARTIFACTS / "opt_cnn_loss.png", ARTIFACTS / "opt_cnn_weights.png")

    payload = {
        "implemented": ["AdamW", "AMSGrad"],
        "reference": "Adam",
        "iterations": 50,
        "quadratic": {
            "lr": quadratic["lr"],
            "betas": quadratic["betas"],
            "weight_decay": quadratic["weight_decay_adam_family"],
            "target": quadratic["target"].tolist(),
            "hessian_diag": quadratic["hessian"].tolist(),
            "weights": snapshot_table(quadratic["paths"]),
            "final_loss": {name: values[-1] for name, values in quadratic["losses"].items()},
        },
        "spike": {
            "spike_at": spike["spike_at"],
            "betas": spike["betas"],
            "lr": spike["lr"],
            "final_effective_step_w0": {
                name: values[-1] for name, values in spike["effective_step"].items()
            },
            "effective_step_right_after_spike": {
                name: values[spike["spike_at"] - 1] for name, values in spike["effective_step"].items()
            },
        },
        "cnn": {
            "batch": network["batch"],
            "lr": network["lr"],
            "weight_decay": network["weight_decay"],
            "watched_weight": network["watched_weight"],
            "initial_watched": network["initial_watched"],
            "final": {
                name: {
                    "loss": row["loss"][-1],
                    "distance_from_init": row["distance"][-1],
                    "watched_weight": row["weight"][-1],
                    "conv_l2_from_init": row["conv_norm"][-1],
                }
                for name, row in network["series"].items()
            },
            "watched_at": {
                name: {str(step): row["weight"][step - 1] for step in (1, 10, 25, 50)}
                for name, row in network["series"].items()
            },
        },
    }
    (ARTIFACTS / "part2_summary.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print("Часть 2 готова. Сводка: artifacts/part2_summary.json", flush=True)


if __name__ == "__main__":
    main()
