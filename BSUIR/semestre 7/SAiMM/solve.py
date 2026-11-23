#!/usr/bin/env python3
"""Контрольная работа, вариант 24.

Практическая работа №5 (однофакторная регрессия):
    Ra = A + B * S^4 + C * S^3

Практическая работа №6 (многофакторная регрессия):
    Ra = B0 + B1*X1 + B2*X2 + B3*X3 + B23*X2*X3 + B33*X3^2
    X1 — подача S, мм/мин
    X2 — диаметр d, мм
    X3 — скорость резания V, м/мин

Коэффициенты — оценки МНК. Адекватность — по критерию методички:
    F = S_y^2 / S_ад^2,  f1 = N - 1,  f2 = N - K.
Модель признаётся адекватной при F > F_табл (alpha = 0.05).
Значимость коэффициентов — t-критерий Стьюдента, дисперсия
коэффициентов D_B = S_ад^2 * (X^T X)^{-1}.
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
ALPHA = 0.05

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
        rows = list(csv.DictReader(handle))
    parsed = []
    for row in rows:
        parsed.append({key: float(value) for key, value in row.items()})
    return parsed


def ols(phi: np.ndarray, y: np.ndarray) -> dict:
    """МНК. phi — матрица регрессоров N x K, первый столбец обычно 1."""
    n, k = phi.shape
    if n <= k:
        raise ValueError(f"Наблюдений {n} не больше числа коэффициентов {k}")
    gram = phi.T @ phi
    try:
        gram_inv = np.linalg.inv(gram)
    except np.linalg.LinAlgError as exc:
        raise RuntimeError("Матрица нормальных уравнений вырождена") from exc
    beta = gram_inv @ (phi.T @ y)
    yhat = phi @ beta
    resid = y - yhat
    sse = float(resid @ resid)
    df = n - k
    sigma2 = sse / df
    cov = sigma2 * gram_inv
    se = np.sqrt(np.clip(np.diag(cov), 0, None))
    sst = float(((y - y.mean()) ** 2).sum())
    return {
        "beta": beta,
        "yhat": yhat,
        "resid": resid,
        "sse": sse,
        "sst": sst,
        "sigma2": sigma2,
        "df": df,
        "se": se,
        "cov": cov,
        "cond": float(np.linalg.cond(phi)),
        "r2": 1.0 - sse / sst if sst > 0 else 1.0,
    }


def course_adequacy(y: np.ndarray, fit: dict) -> dict:
    """Критерий адекватности из методических указаний."""
    n = y.size
    k = fit["beta"].size
    sy2 = float(((y - y.mean()) ** 2).sum()) / (n - 1)
    sad2 = fit["sigma2"]
    f_calc = sy2 / sad2 if sad2 > 0 else float("inf")
    f1 = n - 1
    f2 = n - k
    f_crit = float(stats.f.ppf(1 - ALPHA, f1, f2))
    t_crit = float(stats.t.ppf(1 - ALPHA / 2, f2))
    t_calc = np.abs(fit["beta"]) / np.where(fit["se"] > 0, fit["se"], np.inf)
    p_t = 2 * stats.t.sf(t_calc, f2)
    # Классический критерий значимости регрессии (дополнительно к методичке).
    k_reg = k - 1
    ssr = fit["sst"] - fit["sse"]
    f_reg = (ssr / k_reg) / sad2 if k_reg and sad2 > 0 else float("inf")
    f_reg_crit = float(stats.f.ppf(1 - ALPHA, k_reg, f2))
    mape = float(np.mean(np.abs(fit["resid"]) / np.abs(y)) * 100)
    mae = float(np.mean(np.abs(fit["resid"])))
    return {
        "n": n,
        "k": k,
        "sy2": sy2,
        "sad2": sad2,
        "f_calc": float(f_calc),
        "f1": f1,
        "f2": f2,
        "f_crit": f_crit,
        "adequate": bool(f_calc > f_crit),
        "t_crit": t_crit,
        "t_calc": t_calc,
        "p_t": p_t,
        "significant": t_calc > t_crit,
        "r2": fit["r2"],
        "sse": fit["sse"],
        "sst": fit["sst"],
        "mape_percent": mape,
        "mae": mae,
        "f_reg": float(f_reg),
        "f_reg_crit": f_reg_crit,
        "regression_significant": bool(f_reg > f_reg_crit),
        "cond": fit["cond"],
    }


def fmt(value: float, sig: int = 6) -> str:
    if not np.isfinite(value):
        return str(value)
    return f"{value:.{sig}g}"


def self_check() -> None:
    rng = np.random.default_rng(24)
    x = np.linspace(1.0, 3.0, 12)
    y = 1.5 + 0.2 * x**4 - 0.7 * x**3
    phi = np.column_stack([np.ones_like(x), x**4, x**3])
    fit = ols(phi, y)
    if not np.allclose(fit["beta"], [1.5, 0.2, -0.7], atol=1e-9):
        raise AssertionError(fit["beta"])
    if fit["sse"] > 1e-18:
        raise AssertionError(fit["sse"])

    x1 = rng.uniform(-1, 1, 20)
    x2 = rng.uniform(-1, 1, 20)
    x3 = rng.uniform(-1, 1, 20)
    true = np.array([4.0, -1.0, 0.5, 2.0, -0.3, 0.8])
    phi2 = np.column_stack([np.ones(20), x1, x2, x3, x2 * x3, x3**2])
    y2 = phi2 @ true
    fit2 = ols(phi2, y2)
    if not np.allclose(fit2["beta"], true, atol=1e-8):
        raise AssertionError(fit2["beta"])


def task_one(rows: list[dict[str, float]]) -> dict:
    y = np.array([row["Ra_um"] for row in rows])
    x = np.array([row["S_mm_per_min"] for row in rows])
    # Масштаб держит степени S^3 и S^4 в умеренном диапазоне.
    scale = 100.0
    z = x / scale
    phi = np.column_stack([np.ones_like(z), z**4, z**3])
    fit = ols(phi, y)
    # beta_scaled = [A, B_scaled, C_scaled], Y = A + B_s (S/100)^4 + C_s (S/100)^3
    a, b_s, c_s = fit["beta"]
    se_a, se_bs, se_cs = fit["se"]
    b = b_s / scale**4
    c = c_s / scale**3
    se_b = se_bs / scale**4
    se_c = se_cs / scale**3
    beta = np.array([a, b, c])
    se = np.array([se_a, se_b, se_c])
    names = ["A", "B", "C"]
    # t-критерий не зависит от масштаба: отношение оценка/СКО сохраняется.
    t_calc = np.abs(fit["beta"]) / np.where(fit["se"] > 0, fit["se"], np.inf)
    stat = course_adequacy(y, fit)
    stat["t_calc"] = t_calc
    stat["p_t"] = 2 * stats.t.sf(t_calc, stat["f2"])
    stat["significant"] = t_calc > stat["t_crit"]

    grid = np.linspace(x.min(), x.max(), 400)
    zg = grid / scale
    curve = a + b_s * zg**4 + c_s * zg**3

    return {
        "name": "Практическая работа №5",
        "equation": "Ra = A + B·S^4 + C·S^3",
        "names": names,
        "beta": beta,
        "se": se,
        "beta_scaled": fit["beta"],
        "scale": scale,
        "x": x,
        "y": y,
        "yhat": fit["yhat"],
        "resid": fit["resid"],
        "grid": grid,
        "curve": curve,
        "stat": stat,
        "n_points": [
            {"n": int(row["n"]), "S": row["S_mm_per_min"], "Ra": row["Ra_um"], "Ra_hat": float(yh), "e": float(e)}
            for row, yh, e in zip(rows, fit["yhat"], fit["resid"])
        ],
    }


def code_factor(values: np.ndarray) -> tuple[np.ndarray, float, float, float, float]:
    xmin = float(values.min())
    xmax = float(values.max())
    center = 0.5 * (xmin + xmax)
    half = xmax - center
    if half == 0:
        raise ValueError("Фактор не варьируется")
    coded = (values - center) / half
    return coded, xmin, xmax, center, half


def task_two(rows: list[dict[str, float]]) -> dict:
    y = np.array([row["Ra_um"] for row in rows])
    s = np.array([row["S_mm_per_min"] for row in rows])
    d = np.array([row["d_mm"] for row in rows])
    v = np.array([row["V_m_per_min"] for row in rows])
    x1, s_min, s_max, s_c, s_h = code_factor(s)
    x2, d_min, d_max, d_c, d_h = code_factor(d)
    x3, v_min, v_max, v_c, v_h = code_factor(v)
    phi = np.column_stack([np.ones_like(y), x1, x2, x3, x2 * x3, x3**2])
    fit = ols(phi, y)
    stat = course_adequacy(y, fit)
    names = ["B0", "B1", "B2", "B3", "B23", "B33"]
    b0, b1, b2, b3, b23, b33 = fit["beta"]

    # x = (X - c) / h, затем раскрытие скобок до натуральных S, d, V.
    natural = {
        "const": (
            b0
            - b1 * s_c / s_h
            - b2 * d_c / d_h
            - b3 * v_c / v_h
            + b23 * d_c * v_c / (d_h * v_h)
            + b33 * (v_c**2) / v_h**2
        ),
        "S": b1 / s_h,
        "d": b2 / d_h - b23 * v_c / (d_h * v_h),
        "V": b3 / v_h - b23 * d_c / (d_h * v_h) - 2 * b33 * v_c / v_h**2,
        "dV": b23 / (d_h * v_h),
        "V2": b33 / v_h**2,
    }
    y_natural = (
        natural["const"]
        + natural["S"] * s
        + natural["d"] * d
        + natural["V"] * v
        + natural["dV"] * d * v
        + natural["V2"] * v**2
    )
    if not np.allclose(y_natural, fit["yhat"], atol=1e-8):
        raise AssertionError("Натуральная форма не совпала с кодированной")

    coding = {
        "S": {"min": s_min, "max": s_max, "center": s_c, "half_range": s_h},
        "d": {"min": d_min, "max": d_max, "center": d_c, "half_range": d_h},
        "V": {"min": v_min, "max": v_max, "center": v_c, "half_range": v_h},
    }
    return {
        "name": "Практическая работа №6",
        "equation_coded": "Ra = B0 + B1·x1 + B2·x2 + B3·x3 + B23·x2·x3 + B33·x3^2",
        "names": names,
        "beta": fit["beta"],
        "se": fit["se"],
        "y": y,
        "yhat": fit["yhat"],
        "resid": fit["resid"],
        "coded": np.column_stack([x1, x2, x3]),
        "stat": stat,
        "coding": coding,
        "natural": natural,
        "n_points": [
            {
                "n": int(row["n"]),
                "S": row["S_mm_per_min"],
                "d": row["d_mm"],
                "V": row["V_m_per_min"],
                "x1": float(a),
                "x2": float(b),
                "x3": float(c),
                "Ra": row["Ra_um"],
                "Ra_hat": float(yh),
                "e": float(e),
            }
            for row, a, b, c, yh, e in zip(rows, x1, x2, x3, fit["yhat"], fit["resid"])
        ],
    }


def save_points(path: Path, rows: list[dict], fields: list[str]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row[key] for key in fields})


def plot_task_one(result: dict, path: Path) -> None:
    fig, ax = plt.subplots(figsize=(8.2, 5.0))
    ax.scatter(result["x"], result["y"], s=36, color="#0f6f6a", zorder=3, label="Опыт")
    ax.plot(result["grid"], result["curve"], color="#c4491d", lw=2.0, label="Ra = A + B·S⁴ + C·S³")
    ax.set_xlabel("Подача S, мм/мин")
    ax.set_ylabel("Шероховатость Ra, мкм")
    ax.set_title("Вариант 24. Однофакторная модель")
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
    for row in result["n_points"]:
        ax.annotate(str(row["n"]), (row["Ra"], row["Ra_hat"]), textcoords="offset points", xytext=(4, 4), fontsize=8)
    ax.set_xlim(lo, hi)
    ax.set_ylim(lo, hi)
    ax.set_aspect("equal", adjustable="box")
    ax.set_xlabel("Ra опыт, мкм")
    ax.set_ylabel("Ra расчёт, мкм")
    ax.set_title("Вариант 24. Многофакторная модель")
    ax.legend(frameon=False, loc="upper left")
    fig.tight_layout()
    fig.savefig(path_scatter)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(8.2, 4.6))
    idx = np.arange(1, len(result["resid"]) + 1)
    colors = np.where(result["resid"] >= 0, "#0f6f6a", "#c4491d")
    ax.bar(idx, result["resid"], color=colors, width=0.72)
    ax.axhline(0, color="#222222", lw=0.8)
    ax.set_xlabel("Номер опыта")
    ax.set_ylabel("Остаток, мкм")
    ax.set_title("Остатки многофакторной модели")
    ax.set_xticks(idx)
    fig.tight_layout()
    fig.savefig(path_resid)
    plt.close(fig)


def coef_lines(names: list[str], beta: np.ndarray, se: np.ndarray, stat: dict) -> list[str]:
    lines = []
    for i, name in enumerate(names):
        mark = "значим" if stat["significant"][i] else "незначим"
        lines.append(
            f"  {name} = {fmt(beta[i])}  (СКО {fmt(se[i])}, t = {fmt(stat['t_calc'][i])}, {mark})"
        )
    return lines


def verdict(stat: dict) -> str:
    if stat["adequate"]:
        return (
            f"F = {fmt(stat['f_calc'])} > Fтабл = {fmt(stat['f_crit'])} "
            f"(f1 = {stat['f1']}, f2 = {stat['f2']}). "
            "Дисперсия адекватности значимо меньше дисперсии наблюдений: модель адекватна."
        )
    return (
        f"F = {fmt(stat['f_calc'])} < Fтабл = {fmt(stat['f_crit'])} "
        f"(f1 = {stat['f1']}, f2 = {stat['f2']}). "
        "Расхождение модели с опытом не меньше естественного разброса Ra: модель неадекватна."
    )


def write_report(one: dict, two: dict, path: Path) -> str:
    a, b, c = one["beta"]
    st1 = one["stat"]
    st2 = two["stat"]
    nat = two["natural"]
    lines = [
        "Контрольная работа. Вариант 24.",
        "Дисциплина: основы математического моделирования.",
        "",
        "Исходные данные — таблицы практических работ:",
        "  №5, точение, сталь 20, резец Т15К6, t = 0,5 мм, d = 50 мм, n = 1000 мин⁻¹, N = 26;",
        "  №6, сверление, сталь 40, инструмент Р6М5, N = 16.",
        "Опыты 8 и 9 работы №6 совпадают (Ra = 14,8 мкм при S = 36, d = 40, V = 0,3),",
        "чистая ошибка по этой паре равна нулю и в критерии не используется.",
        "",
        "Критерий адекватности (методические указания), q = 0,05:",
        "  S_y² = Σ(Y − Ȳ)² / (N − 1)",
        "  S_ад² = Σ(Y − Ŷ)² / (N − K)",
        "  F = S_y² / S_ад²,  f1 = N − 1,  f2 = N − K.",
        "  Модель адекватна, если F > Fтабл.",
        "Коэффициент значим, если |t| = |B| / √D_B > tтабл, D_B = S_ад² (XᵀX)⁻¹.",
        "",
        "1. Однофакторная модель",
        "   Ra = A + B·S⁴ + C·S³",
        f"   Ra = {fmt(a)} + ({fmt(b)})·S⁴ + ({fmt(c)})·S³",
        f"   в масштабе S/100: Ra = {fmt(one['beta_scaled'][0])} + ({fmt(one['beta_scaled'][1])})·(S/100)⁴ + ({fmt(one['beta_scaled'][2])})·(S/100)³",
        *coef_lines(one["names"], one["beta"], one["se"], st1),
        f"   R² = {fmt(st1['r2'])}",
        f"   S_y² = {fmt(st1['sy2'])},  S_ад² = {fmt(st1['sad2'])}",
        f"   средняя абсолютная ошибка = {fmt(st1['mae'])} мкм",
        f"   средняя относительная ошибка = {fmt(st1['mape_percent'])} %",
        f"   число обусловленности матрицы регрессоров = {fmt(st1['cond'])}",
        "   " + verdict(st1),
        "   На интервале опыта 20…350 мм/мин расчётная кривая возрастает.",
        "",
        "2. Многофакторная модель",
        "   Факторы кодируются на отрезок [−1; 1]:",
        "   x = (X − Xср) / (Xmax − Xср),  Xср = (Xmin + Xmax) / 2.",
    ]
    for key, title in (("S", "x1, подача S"), ("d", "x2, диаметр d"), ("V", "x3, скорость V")):
        info = two["coding"][key]
        lines.append(
            f"   {title}: min = {fmt(info['min'])}, max = {fmt(info['max'])}, "
            f"Xср = {fmt(info['center'])}, полуразмах = {fmt(info['half_range'])}"
        )
    bts = two["beta"]
    lines += [
        "   В кодированных факторах:",
        f"   Ra = {fmt(bts[0])} + ({fmt(bts[1])})·x1 + ({fmt(bts[2])})·x2 + ({fmt(bts[3])})·x3 + ({fmt(bts[4])})·x2·x3 + ({fmt(bts[5])})·x3²",
        *coef_lines(two["names"], two["beta"], two["se"], st2),
        "   В натуральных факторах (S — мм/мин, d — мм, V — м/мин):",
        (
            "   Ra = "
            f"{fmt(nat['const'])} + ({fmt(nat['S'])})·S + ({fmt(nat['d'])})·d + ({fmt(nat['V'])})·V "
            f"+ ({fmt(nat['dV'])})·d·V + ({fmt(nat['V2'])})·V²"
        ),
        f"   R² = {fmt(st2['r2'])}",
        f"   S_y² = {fmt(st2['sy2'])},  S_ад² = {fmt(st2['sad2'])}",
        f"   средняя абсолютная ошибка = {fmt(st2['mae'])} мкм",
        f"   средняя относительная ошибка = {fmt(st2['mape_percent'])} %",
        "   "
        + (
            "Все коэффициенты значимы при q = 0,05."
            if all(st2["significant"])
            else "Незначимы при q = 0,05: "
            + ", ".join(name for name, flag in zip(two["names"], st2["significant"]) if not flag)
            + ". Они оставлены в уравнении: вид модели задан вариантом."
        ),
        f"   число обусловленности = {fmt(st2['cond'])}",
        "   " + verdict(st2),
        "",
        "Дополнительно, классический F-критерий значимости регрессии",
        "(объяснённая дисперсия против остаточной), не заменяет критерий методички:",
        f"  работа №5: Fрег = {fmt(st1['f_reg'])}, Fтабл = {fmt(st1['f_reg_crit'])}, "
        + ("регрессия значима." if st1["regression_significant"] else "регрессия незначима."),
        f"  работа №6: Fрег = {fmt(st2['f_reg'])}, Fтабл = {fmt(st2['f_reg_crit'])}, "
        + ("регрессия значима." if st2["regression_significant"] else "регрессия незначима."),
        "",
    ]
    text = "\n".join(lines) + "\n"
    path.write_text(text, encoding="utf-8")
    return text


def jsonable_stat(stat: dict) -> dict:
    out = {}
    for key, value in stat.items():
        if isinstance(value, np.ndarray):
            out[key] = value.tolist()
        elif isinstance(value, (np.floating, np.integer)):
            out[key] = value.item()
        else:
            out[key] = value
    return out


def main() -> None:
    self_check()
    OUT.mkdir(exist_ok=True)
    one_rows = read_csv(DATA / "one_factor.csv")
    two_rows = read_csv(DATA / "multi_factor.csv")
    one = task_one(one_rows)
    two = task_two(two_rows)

    save_points(
        OUT / "task5_points.csv",
        one["n_points"],
        ["n", "S", "Ra", "Ra_hat", "e"],
    )
    save_points(
        OUT / "task6_points.csv",
        two["n_points"],
        ["n", "S", "d", "V", "x1", "x2", "x3", "Ra", "Ra_hat", "e"],
    )
    plot_task_one(one, OUT / "task5_fit.png")
    plot_task_two(two, OUT / "task6_pred.png", OUT / "task6_residuals.png")
    text = write_report(one, two, OUT / "result.txt")

    payload = {
        "variant": 24,
        "alpha": ALPHA,
        "task5": {
            "equation": "Ra = A + B*S**4 + C*S**3",
            "coefficients": dict(zip(one["names"], map(float, one["beta"]))),
            "std_error": dict(zip(one["names"], map(float, one["se"]))),
            "scaled_per_100": {
                "A": float(one["beta_scaled"][0]),
                "B_of_(S/100)^4": float(one["beta_scaled"][1]),
                "C_of_(S/100)^3": float(one["beta_scaled"][2]),
            },
            "statistics": jsonable_stat(one["stat"]),
        },
        "task6": {
            "equation_coded": "Ra = B0 + B1*x1 + B2*x2 + B3*x3 + B23*x2*x3 + B33*x3**2",
            "factors": {"x1": "S", "x2": "d", "x3": "V"},
            "coding": two["coding"],
            "coefficients_coded": dict(zip(two["names"], map(float, two["beta"]))),
            "std_error_coded": dict(zip(two["names"], map(float, two["se"]))),
            "coefficients_natural": two["natural"],
            "statistics": jsonable_stat(two["stat"]),
        },
    }
    (OUT / "result.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
