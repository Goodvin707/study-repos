#!/usr/bin/env python3
"""Контрольная работа, вариант 24. Три этапа регрессии.

Практическая работа №5:
    Ra = A + B·S^4 + C·S^3

Практическая работа №6:
    Ra = B0 + B1·x1 + B2·x2 + B3·x3 + B23·x2·x3 + B33·x3^2
    x = X / (max X − min X), как в примере контрольной.
    x1 — подача S, x2 — диаметр d, x3 — скорость V.

Этап I.  Постулируется вид уравнения и замена переменных.
Этап II. Коэффициенты находятся МНК из нормальных уравнений.
Этап III. Значимость коэффициентов (работа №6) и адекватность по Фишеру.

Формулы этапа III сверены с примером контрольной:
    stdev — генеральное СКО, делитель N;
    Stdev — выборочное СКО, делитель N−1;
    DB_j = [(XᵀX)⁻¹]_jj · stdev(Y)²
    t_j = B_j / DB_j
    tкр = qt(0,95; K−1)
    коэффициент значим при t_j > tкр
    Sад = Σ(Y−Ŷ)² / (N−p), p — число значимых коэффициентов
    для однофакторной модели пример берёт p = K
    Fp = Stdev(Y)² / Sад
    Fт = qF(0,95; N−1, N−p)
    модель адекватна при Fp > Fт.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy import stats

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
OUT = ROOT / "results"

plt.rcParams.update(
    {
        "font.family": "DejaVu Sans",
        "axes.titlesize": 13,
        "axes.labelsize": 11,
        "figure.dpi": 140,
        "savefig.dpi": 140,
        "axes.grid": True,
        "grid.alpha": 0.35,
    }
)


def read_csv(path: Path) -> list[dict[str, float]]:
    with path.open(encoding="utf-8", newline="") as handle:
        return [{key: float(value) for key, value in row.items()} for row in csv.DictReader(handle)]


def fmt(value: float, sig: int = 6) -> str:
    if not np.isfinite(value):
        return str(value)
    return f"{value:.{sig}g}"


def code_factor(values: np.ndarray) -> tuple[np.ndarray, float, float]:
    """Кодирование из примера контрольной: x = X / (max − min)."""
    span = float(values.max() - values.min())
    if span == 0:
        raise ValueError("Фактор не варьируется")
    return values / span, float(values.min()), float(values.max())


def fit_mnk(phi: np.ndarray, y: np.ndarray) -> dict:
    gram = phi.T @ phi
    rhs = phi.T @ y
    beta = np.linalg.solve(gram, rhs)
    yhat = phi @ beta
    resid = y - yhat
    return {
        "beta": beta,
        "yhat": yhat,
        "resid": resid,
        "sse": float(resid @ resid),
        "gram": gram,
        "rhs": rhs,
        "c_diag": np.diag(np.linalg.inv(gram)),
        "cond": float(np.linalg.cond(phi)),
    }


def population_variance(y: np.ndarray) -> float:
    """Mathcad stdev(y)², делитель N."""
    return float(np.sum((y - y.mean()) ** 2) / y.size)


def sample_variance(y: np.ndarray) -> float:
    """Mathcad Stdev(y)², делитель N−1."""
    return float(np.sum((y - y.mean()) ** 2) / (y.size - 1))


def student_test(beta: np.ndarray, c_diag: np.ndarray, y_reg: np.ndarray) -> dict:
    db = c_diag * population_variance(y_reg)
    t_calc = beta / db
    t_crit = float(stats.t.ppf(0.95, beta.size - 1))
    significant = t_calc > t_crit
    return {
        "db": db,
        "t": t_calc,
        "t_crit": t_crit,
        "df": beta.size - 1,
        "significant": significant,
        "p": int(np.sum(significant)),
    }


def fisher_test(y: np.ndarray, yhat: np.ndarray, p: int) -> dict:
    n = y.size
    if p >= n:
        raise ValueError("p должно быть меньше N")
    sse = float(np.sum((y - yhat) ** 2))
    s_ad = sse / (n - p)
    s_y = sample_variance(y)
    f_calc = s_y / s_ad
    f_crit = float(stats.f.ppf(0.95, n - 1, n - p))
    sst = float(np.sum((y - y.mean()) ** 2))
    return {
        "n": n,
        "p": p,
        "sse": sse,
        "s_ad": s_ad,
        "s_y": s_y,
        "f_calc": f_calc,
        "f1": n - 1,
        "f2": n - p,
        "f_crit": f_crit,
        "adequate": bool(f_calc > f_crit),
        "r2": 1.0 - sse / sst,
        "mae": float(np.mean(np.abs(y - yhat))),
        "mape": float(np.mean(np.abs(y - yhat) / np.abs(y)) * 100),
    }


def check_example() -> None:
    """Пример контрольной: однофакторная y=b0·b1^X и многофакторная степенная."""
    y = np.array(
        [9.54, 0.74, 6.13, 0.51, 3.09, 7.79, 2, 0.72, 5.3, 1.29, 5.86, 1.59, 1.37, 1.94, 1.59, 2.21, 3, 2.23, 3.87, 3.97, 4.93, 5.6, 6.76, 9.41, 8.76, 11.2]
    )
    x = np.array([340, 65, 245, 20, 185, 278, 135, 40, 235, 60, 235, 80, 90, 100, 100, 120, 140, 160, 180, 200, 220, 265, 280, 300, 315, 350], dtype=float)
    ys = np.log(y)
    fit = fit_mnk(np.column_stack([np.ones_like(x), x]), ys)
    yhat = np.exp(fit["beta"][0]) * np.exp(fit["beta"][1]) ** x
    fish = fisher_test(y, yhat, p=2)
    if not np.allclose(fit["beta"], [-0.44090806, 0.00869177], rtol=1e-6):
        raise AssertionError(fit["beta"])
    if abs(fish["f_calc"] - 11.44380449) > 1e-6:
        raise AssertionError(fish["f_calc"])

    ra = np.array([10.7, 9.6, 8.9, 8.0, 11.4, 10.6, 13.9, 14.8, 14.8, 18.3, 18.0, 10.0, 8.7, 14.1, 14.8, 16.5])
    feed = np.array([43, 28, 74, 48, 32, 24, 28, 36, 36, 36, 48, 48, 69, 66, 56, 63], dtype=float)
    diameter = np.array([80, 80, 60, 60, 60, 60, 40, 40, 40, 40, 20, 34, 54, 30, 30, 30], dtype=float)
    speed = np.array([0.1, 0.1, 0.05, 0.05, 0.15, 0.15, 0.3, 0.3, 0.3, 0.5, 0.5, 0.1, 0.05, 0.2, 0.25, 0.3])
    coded = [code_factor(values)[0] for values in (feed, diameter, speed)]
    ys = np.log(ra)
    phi = np.column_stack([np.ones(16), np.log(coded[0]), np.log(coded[1]), np.log(coded[2])])
    fit = fit_mnk(phi, ys)
    if not np.allclose(fit["beta"], [2.98942032, 0.24754902, 0.11640579, 0.40842002], rtol=1e-6):
        raise AssertionError(fit["beta"])
    test = student_test(fit["beta"], fit["c_diag"], ys)
    if test["p"] != 3:
        raise AssertionError((test["p"], test["t"]))
    yhat = np.exp(fit["yhat"])
    fish = fisher_test(ra, yhat, p=test["p"])
    if abs(fish["s_ad"] - 0.00145029) > 1e-7 or abs(fish["f_crit"] - 2.533055) > 1e-4:
        raise AssertionError(fish)


def task_one(rows: list[dict[str, float]]) -> dict:
    y = np.array([row["Ra_um"] for row in rows])
    x = np.array([row["S_mm_per_min"] for row in rows])
    # Степени подачи велики, нормальные уравнения решаются в масштабе S/100
    # и переводятся обратно: B = B_масш / 100^4, C = C_масш / 100^3.
    scale = 100.0
    z = x / scale
    phi = np.column_stack([np.ones_like(z), z**4, z**3])
    fit = fit_mnk(phi, y)
    a, b_s, c_s = fit["beta"]
    beta = np.array([a, b_s / scale**4, c_s / scale**3])
    yhat = a + b_s * z**4 + c_s * z**3
    if not np.allclose(yhat, fit["yhat"]):
        raise AssertionError("Масштаб однофакторной модели не сошёлся")
    fish = fisher_test(y, yhat, p=3)
    grid = np.linspace(x.min(), x.max(), 400)
    curve = beta[0] + beta[1] * grid**4 + beta[2] * grid**3
    return {
        "beta": beta,
        "beta_scaled": fit["beta"],
        "scale": scale,
        "gram": fit["gram"],
        "rhs": fit["rhs"],
        "x": x,
        "y": y,
        "yhat": yhat,
        "grid": grid,
        "curve": curve,
        "fish": fish,
        "cond": fit["cond"],
        "points": [
            {"n": int(row["n"]), "S": row["S_mm_per_min"], "Ra": row["Ra_um"], "Ra_hat": float(pred), "e": float(err)}
            for row, pred, err in zip(rows, yhat, y - yhat)
        ],
    }


def task_two(rows: list[dict[str, float]]) -> dict:
    y = np.array([row["Ra_um"] for row in rows])
    raw = {
        "S": np.array([row["S_mm_per_min"] for row in rows]),
        "d": np.array([row["d_mm"] for row in rows]),
        "V": np.array([row["V_m_per_min"] for row in rows]),
    }
    coded = {}
    limits = {}
    for name, values in raw.items():
        coded[name], low, high = code_factor(values)
        limits[name] = {"min": low, "max": high, "span": high - low}
    x1, x2, x3 = coded["S"], coded["d"], coded["V"]
    phi = np.column_stack([np.ones_like(y), x1, x2, x3, x2 * x3, x3**2])
    names = ["B0", "B1", "B2", "B3", "B23", "B33"]
    fit = fit_mnk(phi, y)
    test = student_test(fit["beta"], fit["c_diag"], y)
    fish = fisher_test(y, fit["yhat"], p=test["p"])
    spans = {name: limits[name]["span"] for name in limits}
    # Раскрытие x = X/span до натуральных S, d, V. Та же поверхность МНК.
    b0, b1, b2, b3, b23, b33 = fit["beta"]
    natural = {
        "const": float(b0),
        "S": float(b1 / spans["S"]),
        "d": float(b2 / spans["d"]),
        "V": float(b3 / spans["V"]),
        "dV": float(b23 / (spans["d"] * spans["V"])),
        "V2": float(b33 / spans["V"] ** 2),
    }
    y_natural = (
        natural["const"]
        + natural["S"] * raw["S"]
        + natural["d"] * raw["d"]
        + natural["V"] * raw["V"]
        + natural["dV"] * raw["d"] * raw["V"]
        + natural["V2"] * raw["V"] ** 2
    )
    if not np.allclose(y_natural, fit["yhat"], atol=1e-8):
        raise AssertionError("Натуральная форма не совпала с кодированной")
    return {
        "names": names,
        "beta": fit["beta"],
        "limits": limits,
        "test": test,
        "fish": fish,
        "cond": fit["cond"],
        "natural": natural,
        "y": y,
        "yhat": fit["yhat"],
        "points": [
            {
                "n": int(row["n"]),
                "S": row["S_mm_per_min"],
                "d": row["d_mm"],
                "V": row["V_m_per_min"],
                "x1": float(a),
                "x2": float(b),
                "x3": float(c),
                "Ra": row["Ra_um"],
                "Ra_hat": float(pred),
                "e": float(err),
            }
            for row, a, b, c, pred, err in zip(rows, x1, x2, x3, fit["yhat"], y - fit["yhat"])
        ],
    }


def verdict(fish: dict) -> str:
    relation = ">" if fish["adequate"] else "<"
    decision = "модель адекватна" if fish["adequate"] else "модель неадекватна"
    return (
        f"Fp = {fmt(fish['f_calc'])} {relation} Fт = {fmt(fish['f_crit'])} "
        f"(f1 = {fish['f1']}, f2 = {fish['f2']}). {decision.capitalize()}."
    )


def write_report(one: dict, two: dict, path: Path) -> str:
    a, b, c = one["beta"]
    fish1 = one["fish"]
    beta = two["beta"]
    fish2 = two["fish"]
    test = two["test"]
    nat = two["natural"]
    sig_names = [name for name, flag in zip(two["names"], test["significant"]) if flag]
    insig_names = [name for name, flag in zip(two["names"], test["significant"]) if not flag]
    lines = [
        "Контрольная работа. Вариант 24.",
        "Обе модели строятся в три этапа.",
        "",
        "1. Практическая работа №5. Однофакторная регрессия",
        "Опыт: точение стали 20, резец Т15К6, t = 0,5 мм, d = 50 мм, n = 1000 мин⁻¹, N = 26.",
        "",
        "Этап I. Вид уравнения задан вариантом:",
        "  Ra = A + B·S⁴ + C·S³,  S — подача, мм/мин.",
        "  По коэффициентам модель уже линейна. Замена переменных для МНК:",
        "  Z1 = (S/100)⁴,  Z2 = (S/100)³,  Ra = A + B100·Z1 + C100·Z2,",
        "  затем B = B100/100⁴, C = C100/100³.",
        "",
        "Этап II. Нормальные уравнения для Z1, Z2. Решение:",
        f"  A = {fmt(a)}",
        f"  B = {fmt(b)}",
        f"  C = {fmt(c)}",
        f"  Ra = {fmt(a)} + ({fmt(b)})·S⁴ + ({fmt(c)})·S³",
        f"  или Ra = {fmt(one['beta_scaled'][0])} + ({fmt(one['beta_scaled'][1])})·(S/100)⁴ + ({fmt(one['beta_scaled'][2])})·(S/100)³",
        "",
        "Этап III. Адекватность. В однофакторном примере p = K = 3.",
        f"  Sад = {fmt(fish1['s_ad'])},  Stdev(Ra)² = {fmt(fish1['s_y'])}",
        f"  R² = {fmt(fish1['r2'])}, средняя абсолютная ошибка = {fmt(fish1['mae'])} мкм,",
        f"  средняя относительная ошибка = {fmt(fish1['mape'])} %.",
        "  " + verdict(fish1),
        "  На интервале опыта 20…350 мм/мин расчётная кривая возрастает.",
        "",
        "2. Практическая работа №6. Многофакторная регрессия",
        "Опыт: сверление, сталь 40, инструмент Р6М5, N = 16.",
        "Опыты 8 и 9 совпадают, поэтому чистая ошибка воспроизводимости равна нулю и не используется.",
        "",
        "Этап I. Вид уравнения задан вариантом:",
        "  Ra = B0 + B1·X1 + B2·X2 + B3·X3 + B23·X2·X3 + B33·X3².",
        "  Факторы кодируются формулой примера контрольной, x = X / (max X − min X):",
    ]
    titles = {"S": "x1, подача S, мм/мин", "d": "x2, диаметр d, мм", "V": "x3, скорость V, м/мин"}
    for key, title in titles.items():
        limits = two["limits"][key]
        lines.append(
            f"  {title}: min = {fmt(limits['min'])}, max = {fmt(limits['max'])}, "
            f"max−min = {fmt(limits['span'])}"
        )
    lines += [
        "  После кодирования регрессоры линейной модели: 1, x1, x2, x3, x2·x3, x3².",
        "  Логарифмирование не применяется: уравнение варианта линейно по коэффициентам.",
        "",
        "Этап II. МНК, B = (XᵀX)⁻¹ XᵀY:",
        f"  Ra = {fmt(beta[0])} + ({fmt(beta[1])})·x1 + ({fmt(beta[2])})·x2 + ({fmt(beta[3])})·x3 + ({fmt(beta[4])})·x2·x3 + ({fmt(beta[5])})·x3²",
        "  Та же поверхность в натуральных S, d, V:",
        (
            f"  Ra = {fmt(nat['const'])} + ({fmt(nat['S'])})·S + ({fmt(nat['d'])})·d + ({fmt(nat['V'])})·V "
            f"+ ({fmt(nat['dV'])})·d·V + ({fmt(nat['V2'])})·V²"
        ),
        "",
        "Этап III. Значимость коэффициентов, затем адекватность.",
        f"  tкр = qt(0,95; K−1) = qt(0,95; {test['df']}) = {fmt(test['t_crit'])}.",
        "  Коэффициент значим при t > tкр.",
    ]
    for i, name in enumerate(two["names"]):
        mark = "значим" if test["significant"][i] else "незначим"
        lines.append(
            f"  {name} = {fmt(beta[i])}, DB = {fmt(test['db'][i])}, t = {fmt(test['t'][i])}, {mark}"
        )
    if sig_names:
        lines.append("  Значимые коэффициенты: " + ", ".join(sig_names) + f". p = {test['p']}.")
    else:
        lines.append(f"  Значимых коэффициентов нет. p = {test['p']}.")
    if insig_names:
        lines.append("  Не превзошли tкр: " + ", ".join(insig_names) + ".")
    lines += [
        f"  Дисперсия адекватности считается по p, а не по полному K: Sад = Σ(Ra−Ŷ)² / (N−p).",
        f"  Sад = {fmt(fish2['s_ad'])},  Stdev(Ra)² = {fmt(fish2['s_y'])}",
        f"  R² = {fmt(fish2['r2'])}, средняя абсолютная ошибка = {fmt(fish2['mae'])} мкм,",
        f"  средняя относительная ошибка = {fmt(fish2['mape'])} %.",
        "  " + verdict(fish2),
        "",
    ]
    text = "\n".join(lines) + "\n"
    path.write_text(text, encoding="utf-8")
    return text


def save_points(path: Path, rows: list[dict], fields: list[str]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row[key] for key in fields})


def plot_task_one(result: dict, path: Path) -> None:
    fig, ax = plt.subplots(figsize=(8.2, 5.0))
    ax.scatter(result["x"], result["y"], s=36, color="#0f6f6a", zorder=3, label="Опыт")
    ax.plot(result["grid"], result["curve"], color="#c4491d", lw=2.0, label="Этап II: Ra = A + B·S⁴ + C·S³")
    ax.set_xlabel("Подача S, мм/мин")
    ax.set_ylabel("Шероховатость Ra, мкм")
    ax.set_title("Вариант 24. Работа №5")
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def plot_task_two(result: dict, path_scatter: Path, path_resid: Path) -> None:
    y = result["y"]
    yhat = result["yhat"]
    fig, ax = plt.subplots(figsize=(6.4, 6.0))
    lo = min(y.min(), yhat.min()) - 0.5
    hi = max(y.max(), yhat.max()) + 0.5
    ax.plot([lo, hi], [lo, hi], color="#888888", lw=1, label="Идеальное совпадение")
    ax.scatter(y, yhat, s=42, color="#0f6f6a", zorder=3, label="Опыты")
    for row in result["points"]:
        ax.annotate(str(row["n"]), (row["Ra"], row["Ra_hat"]), textcoords="offset points", xytext=(4, 4), fontsize=8)
    ax.set_xlim(lo, hi)
    ax.set_ylim(lo, hi)
    ax.set_aspect("equal", adjustable="box")
    ax.set_xlabel("Ra опыт, мкм")
    ax.set_ylabel("Ra расчёт, мкм")
    ax.set_title("Вариант 24. Работа №6")
    ax.legend(frameon=False, loc="upper left")
    fig.tight_layout()
    fig.savefig(path_scatter)
    plt.close(fig)

    resid = y - yhat
    fig, ax = plt.subplots(figsize=(8.2, 4.6))
    idx = np.arange(1, resid.size + 1)
    ax.bar(idx, resid, color=np.where(resid >= 0, "#0f6f6a", "#c4491d"), width=0.72)
    ax.axhline(0, color="#222222", lw=0.8)
    ax.set_xlabel("Номер опыта")
    ax.set_ylabel("Остаток, мкм")
    ax.set_title("Остатки работы №6")
    ax.set_xticks(idx)
    fig.tight_layout()
    fig.savefig(path_resid)
    plt.close(fig)


def jsonable(value):
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, (np.floating, np.integer)):
        return value.item()
    if isinstance(value, dict):
        return {key: jsonable(item) for key, item in value.items()}
    return value


def main() -> None:
    check_example()
    OUT.mkdir(exist_ok=True)
    one = task_one(read_csv(DATA / "one_factor.csv"))
    two = task_two(read_csv(DATA / "multi_factor.csv"))
    save_points(OUT / "task5_points.csv", one["points"], ["n", "S", "Ra", "Ra_hat", "e"])
    save_points(OUT / "task6_points.csv", two["points"], ["n", "S", "d", "V", "x1", "x2", "x3", "Ra", "Ra_hat", "e"])
    plot_task_one(one, OUT / "task5_fit.png")
    plot_task_two(two, OUT / "task6_pred.png", OUT / "task6_residuals.png")
    text = write_report(one, two, OUT / "result.txt")
    payload = {
        "variant": 24,
        "stages": ["вид уравнения и замена переменных", "МНК", "значимость и адекватность"],
        "task5": {
            "equation": "Ra = A + B*S**4 + C*S**3",
            "coefficients": {"A": float(one["beta"][0]), "B": float(one["beta"][1]), "C": float(one["beta"][2])},
            "scaled_per_100": {
                "A": float(one["beta_scaled"][0]),
                "B100": float(one["beta_scaled"][1]),
                "C100": float(one["beta_scaled"][2]),
            },
            "fisher": jsonable(one["fish"]),
        },
        "task6": {
            "coding": "x = X / (max(X) - min(X))",
            "limits": two["limits"],
            "coefficients_coded": dict(zip(two["names"], map(float, two["beta"]))),
            "student": jsonable({key: two["test"][key] for key in ("db", "t", "t_crit", "df", "p")}),
            "significant": dict(zip(two["names"], map(bool, two["test"]["significant"]))),
            "coefficients_natural": two["natural"],
            "fisher": jsonable(two["fish"]),
        },
    }
    (OUT / "result.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
