"""Собрать REPORT.md и ноутбук с уже посчитанными рисунками."""

from __future__ import annotations

import base64
import json
from pathlib import Path

import nbformat
from nbformat.v4 import new_code_cell, new_markdown_cell, new_notebook, new_output

ARTIFACTS = Path("artifacts")
ROOT = Path(".")


def load(name: str) -> dict:
    return json.loads((ARTIFACTS / name).read_text(encoding="utf-8"))


def pct(value: float) -> str:
    return f"{value * 100:.1f}%"


def write_report(part1: dict, part2: dict, narrative: dict) -> None:
    lines = [
        "# Лабораторная работа. Свёрточные нейронные сети (CIFAR-10)",
        "",
        narrative["lead"],
        "",
        "## 1. Данные",
        "",
        "CIFAR-10: 50 000 обучающих и 10 000 тестовых цветных изображений 32×32, 10 классов "
        "(самолёт, автомобиль, птица, кошка, олень, собака, лягушка, лошадь, корабль, грузовик).",
        "",
        "- Пиксели переведены в диапазон [0, 1] делением на 255.",
        "- Метки переведены в one-hot длины 10.",
        "- Из обучающей части отложены 5 000 изображений на валидацию (seed 42). Тест не используется при выборе эпохи.",
        "- Функция потерь — categorical cross-entropy через log-softmax. Это численно устойчивая форма пары «softmax на 10 нейронах + categorical cross-entropy».",
        "- Оптимизатор части 1 — Adam.",
        "",
        "## 2. Архитектуры",
        "",
        "Сравниваются три конфигурации, чтобы не сваливать все изменения в одну кучу.",
        "",
        "| Модель | Что меняется |",
        "| --- | --- |",
    ]
    for model in part1["models"]:
        lines.append(f"| {model['title']} | {model['notes']} |")
    lines += [
        "",
        "Базовая сеть: Conv 32 → ReLU → Pool, Conv 64 → ReLU → Pool, Conv 128 → ReLU → Pool, "
        "Dropout 0.3, Dense 256, Dropout 0.3, Dense 10. После трёх пулингов карта имеет размер 4×4.",
        "",
        "Сеть «BN и глубина» добавляет свёртку в первых двух блоках, BatchNorm после каждой свёртки "
        "(bias у свёртки выключен) и более сильный Dropout: 0.15 / 0.25 / 0.35 / 0.5.",
        "",
        "## 3. Результаты обучения",
        "",
        f"Каждая модель обучалась {part1['epochs']} эпох. Для теста взят чекпоинт с лучшей валидационной точностью.",
        "",
        "| Модель | Параметры | Batch | Лучшая эпоха | Val | Тест | Тест последней эпохи |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for model in part1["models"]:
        lines.append(
            f"| {model['title']} | {model['parameters']} | {model['batch_size']} | {model['best_epoch']} | "
            f"{pct(model['best_val_acc'])} | {pct(model['test_acc'])} | {pct(model['last_test_acc'])} |"
        )
    lines += ["", "### Что именно повлияло", ""]
    lines += [f"- {item}" for item in narrative["what_helped"]]
    lines += ["", "### Проблемы и как они обойдены", ""]
    lines += [f"- {item}" for item in narrative["problems"]]
    lines += [
        "",
        "Кривые: `artifacts/baseline_curves.png`, `artifacts/architecture_curves.png`, "
        "`artifacts/improved_curves.png`, `artifacts/comparison_curves.png`.",
        "",
        "Матрицы ошибок: `artifacts/baseline_confusion.png`, `artifacts/architecture_confusion.png`, "
        "`artifacts/improved_confusion.png`.",
        "",
        "### Самые частые путаницы на тесте",
        "",
    ]
    for model in part1["models"]:
        lines.append(f"**{model['title']}.** " + "; ".join(
            f"{pair['true']} → {pair['pred']} ({pair['count']})" for pair in model["top_confusions"][:5]
        ) + ".")
        lines.append("")
    lines += [
        "Полнота по классам лежит в `artifacts/*_recall.png`. Примеры с подписями «истина / прогноз» — "
        "в `artifacts/*_examples.png` и `artifacts/*_mistakes.png`.",
        "",
        "## 4. Фильтры первого слоя",
        "",
        "Ядра первой свёртки имеют размер 3×3×3 и показаны как цветные клетки "
        "(`artifacts/baseline_filters.png`, `artifacts/improved_filters.png`). "
        "Рядом сохранены те же ядра до обучения: структура, которая видна после обучения, "
        "не была зашита в инициализацию.",
        "",
        "## 5. Другой датасет — что пришлось бы менять в этой же сети",
        "",
        "### MNIST",
        "",
        narrative["mnist"],
        "",
        "### CIFAR-100",
        "",
        narrative["cifar100"],
        "",
        "### ImageNet",
        "",
        narrative["imagenet"],
        "",
        "## 6. AdamW и AMSGrad",
        "",
        "Реализованы AdamW и AMSGrad (и эталонный Adam для сравнения). Формулы совпадают с PyTorch 2.15, "
        "это проверяет `tests/test_core.py`: несколько шагов на случайных градиентах дают те же веса, "
        "что `torch.optim.Adam`, `AdamW` и `Adam(amsgrad=True)`.",
        "",
        "- Adam: λθ прибавляется к градиенту и поэтому попадает в оба момента.",
        "- AdamW: θ ← θ − lr·λ·θ делается отдельно, моменты считаются по чистому градиенту.",
        "- AMSGrad: в знаменателе не текущий второй момент, а максимум за всю историю шагов.",
        "",
    ]
    lines += [f"- {item}" for item in narrative["optimizers"]]
    q = part2["quadratic"]
    lines += [
        "",
        f"Квадратичный прогон: 50 итераций, lr={q['lr']}, betas={q['betas']}, λ={q['weight_decay']}, "
        f"минимум в {q['target']}, диагональ гессиана {q['hessian_diag']}.",
        "",
        "| Оптимизатор | Итерация | w0 | w1 |",
        "| --- | ---: | ---: | ---: |",
    ]
    for row in q["weights"]:
        lines.append(
            f"| {row['optimizer']} | {row['iteration']} | {row['w0']:.4f} | {row['w1']:.4f} |"
        )
    lines += [
        "",
        "Конечная квадратичная потеря (без самого штрафа weight decay): "
        + ", ".join(f"{name} = {value:.4f}" for name, value in q["final_loss"].items())
        + ".",
        "",
        "Рисунки: `artifacts/opt_trajectories.png`, `artifacts/opt_weight_coords.png`, "
        "`artifacts/opt_quadratic_loss.png`, `artifacts/opt_amsgrad_spike.png`, "
        "`artifacts/opt_cnn_loss.png`, `artifacts/opt_cnn_weights.png`.",
        "",
        "### 50 шагов на базовой CNN и одном батче CIFAR-10",
        "",
        f"Батч {part2['cnn']['batch']}, lr={part2['cnn']['lr']}, weight decay {part2['cnn']['weight_decay']}. "
        f"Наблюдаемый вес `{part2['cnn']['watched_weight']}`, старт {part2['cnn']['initial_watched']:.6f}.",
        "",
        "| Оптимизатор | Потеря | ‖θ−θ₀‖ | Наблюдаемый вес | ‖ΔW‖ первого слоя |",
        "| --- | ---: | ---: | ---: | ---: |",
    ]
    for name, row in part2["cnn"]["final"].items():
        lines.append(
            f"| {name} | {row['loss']:.4f} | {row['distance_from_init']:.4f} | "
            f"{row['watched_weight']:.6f} | {row['conv_l2_from_init']:.6f} |"
        )
    lines += [
        "",
        "Тот же вес на итерациях 1, 10, 25 и 50:",
        "",
        "| Оптимизатор | 1 | 10 | 25 | 50 |",
        "| --- | ---: | ---: | ---: | ---: |",
    ]
    for name, series in part2["cnn"]["watched_at"].items():
        lines.append(
            f"| {name} | {series['1']:.6f} | {series['10']:.6f} | {series['25']:.6f} | {series['50']:.6f} |"
        )
    lines += [
        "",
        "## Как повторить",
        "",
        "```bash",
        "pip install -r requirements.txt --extra-index-url https://download.pytorch.org/whl/cpu",
        "python -m lab.part1 --epochs 20",
        "python -m lab.part2",
        "python -m lab.publish",
        "python tests/test_core.py",
        "```",
        "",
        "Отчёт с рисунками в браузере: каталог `site`, команда `npm run dev -- -p 4317`.",
        "",
    ]
    (ROOT / "REPORT.md").write_text("\n".join(lines), encoding="utf-8")


def _png_output(path: Path):
    data = base64.b64encode(path.read_bytes()).decode("ascii")
    return new_output(
        output_type="display_data",
        data={"image/png": data, "text/plain": f"<{path.name}>"},
    )


def write_notebook(part1: dict, narrative: dict) -> None:
    cells = []

    def md(text: str) -> None:
        cells.append(new_markdown_cell(text))

    def code(source: str, outputs=None) -> None:
        cell = new_code_cell(source)
        if outputs:
            cell["outputs"] = outputs
            cell["execution_count"] = 1
        cells.append(cell)

    md(
        "# Лабораторная. CNN на CIFAR-10\n\n"
        "Ноутбук показывает уже посчитанный эксперимент. Повторить обучение можно командой "
        "`python -m lab.part1 --epochs 20`, сравнение оптимизаторов — `python -m lab.part2`.\n\n"
        + narrative["lead"]
    )
    md("## Данные, функция потерь и модели\n\nКод живёт в пакете `lab` и приведён здесь целиком в ключевых местах.")
    code(
        "from lab.data import CLASS_NAMES_RU\n"
        "from lab.loss import categorical_crossentropy, to_one_hot\n"
        "from lab.models import BaselineCNN, ImprovedCNN, count_parameters\n"
        "import torch\n\n"
        "print(CLASS_NAMES_RU)\n"
        "labels = torch.tensor([0, 3, 9])\n"
        "print(to_one_hot(labels))\n"
        "logits = torch.randn(3, 10)\n"
        "print(float(categorical_crossentropy(logits, to_one_hot(labels))))\n"
        "print('baseline', count_parameters(BaselineCNN()))\n"
        "print('improved', count_parameters(ImprovedCNN()))\n"
    )
    md(
        "Пиксели делятся на 255 и лежат в [0, 1]. One-hot собирается `to_one_hot`. "
        "В `categorical_crossentropy` softmax сидит внутри `log_softmax`: отдельный выходной softmax "
        "дал бы ту же функцию потерь, но хуже вёл бы себя численно."
    )
    md("## Результаты трёх моделей\n\n" + "\n".join(f"- {item}" for item in narrative["what_helped"]))
    image_names = [
        "comparison_curves.png",
        "comparison_test.png",
        "baseline_curves.png",
        "architecture_curves.png",
        "augmented_curves.png",
        "improved_curves.png",
        "baseline_confusion.png",
        "architecture_confusion.png",
        "augmented_confusion.png",
        "improved_confusion.png",
        "baseline_examples.png",
        "architecture_examples.png",
        "augmented_examples.png",
        "improved_examples.png",
        "baseline_mistakes.png",
        "improved_mistakes.png",
        "baseline_filters_init.png",
        "baseline_filters.png",
        "improved_filters_init.png",
        "improved_filters.png",
    ]
    for name in image_names:
        path = ARTIFACTS / name
        if path.exists():
            code(f"from IPython.display import Image, display\ndisplay(Image('{path.as_posix()}'))", [_png_output(path)])
    md("## Выводы по архитектуре\n\n" + "\n".join(f"- {item}" for item in narrative["problems"]))
    md("## MNIST\n\n" + narrative["mnist"])
    md("## CIFAR-100\n\n" + narrative["cifar100"])
    md("## ImageNet\n\n" + narrative["imagenet"])
    md("## AdamW и AMSGrad\n\n" + "\n".join(f"- {item}" for item in narrative["optimizers"]))
    for name in (
        "opt_trajectories.png",
        "opt_weight_coords.png",
        "opt_quadratic_loss.png",
        "opt_amsgrad_spike.png",
        "opt_cnn_loss.png",
        "opt_cnn_weights.png",
    ):
        path = ARTIFACTS / name
        if path.exists():
            code(
                f"from IPython.display import Image, display\ndisplay(Image('{path.as_posix()}'))",
                [_png_output(path)],
            )
    md(
        "Проверка реализаций против PyTorch:\n\n```bash\npython tests/test_core.py\n```\n\n"
        f"Тестовая точность в этом прогоне: "
        + ", ".join(f"{model['title']} {pct(model['test_acc'])}" for model in part1["models"])
        + "."
    )
    notebook = new_notebook(
        cells=cells,
        metadata={
            "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
            "language_info": {"name": "python", "pygments_lexer": "ipython3"},
        },
    )
    path = ROOT / "lab08_cnn.ipynb"
    nbformat.write(notebook, path)
    print("notebook", path, "cells", len(cells))


def sync_site() -> None:
    """Копии, которые читает Next.js. Каталог site самодостаточен для деплоя."""
    public = Path("site/public/lab")
    content = Path("site/content")
    public.mkdir(parents=True, exist_ok=True)
    content.mkdir(parents=True, exist_ok=True)
    for path in ARTIFACTS.glob("*.png"):
        target = public / path.name
        target.write_bytes(path.read_bytes())
    for name in ("part1_summary.json", "part2_summary.json", "narrative.json"):
        (content / name).write_text((ARTIFACTS / name).read_text(encoding="utf-8"), encoding="utf-8")
    print("site sync", public)


def main() -> None:
    part1 = load("part1_summary.json")
    part2 = load("part2_summary.json")
    narrative = load("narrative.json")
    write_report(part1, part2, narrative)
    write_notebook(part1, narrative)
    sync_site()
    print("REPORT.md готов")


if __name__ == "__main__":
    main()
