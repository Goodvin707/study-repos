#!/usr/bin/env python3
"""Лабораторная работа № 2. Датчики базовой и обычной случайной величины.

Считает отчёт по номеру в журнале и записывает его в файл Markdown.
"""

from __future__ import annotations

import argparse
import math
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path


M_TABLE = [108741, 125793, 114638, 137591, 143769, 157932, 117638, 139657, 196739, 162971, 195397]
GAMMA_TABLE = [32771, 68938, 39289, 17539, 41953, 86402, 76304, 62961, 58219, 21783, 37791]
SEED_TABLE = [64953, 84407, 39106, 60827, 59017, 10549, 29165, 43792, 95710, 78501, 53206]
C_TABLE = [9756, 6893, 3928, 1753, 4195, 8640, 7630, 6296, 5821, 2178, 3779]
BETA_TABLE = [14638, 13591, 14376, 17932, 11768, 13967, 96739, 16297, 25793, 11463, 13591]
PROBS = [
    [10, 30, 18, 22, 15, 5],
    [15, 21, 25, 10, 9, 20],
    [5, 10, 15, 40, 20, 10],
    [7, 20, 23, 10, 15, 25],
    [10, 25, 30, 5, 20, 10],
    [20, 25, 10, 30, 5, 10],
    [8, 30, 12, 20, 10, 20],
    [10, 33, 7, 20, 20, 10],
    [35, 15, 10, 3, 17, 20],
    [15, 20, 15, 30, 10, 10],
    [13, 27, 10, 15, 5, 30],
]
WALK = [
    (40, 30, 0, 300),
    (35, 45, 1, 250),
    (27, 35, 12, 45),
    (43, 28, 5, 300),
    (51, 35, 0, 400),
    (34, 37, 8, 50),
    (39, 43, 2, 25),
    (55, 35, 3, 100),
    (60, 10, 4, 350),
    (28, 56, 0, 500),
    (33, 57, 10, 60),
]
UNIFORM = [
    (10, 17),
    (12, 25),
    (11, 39),
    (13, 17),
    (14, 41),
    (15, 26),
    (7, 19),
    (17, 66),
    (19, 58),
    (16, 21),
    (18, 39),
]

FAMILY_TITLE = {
    "lemer": "Мультипликативный метод (алгоритм Лемера)",
    "linear": "Метод линейных формул (конгруэнтный), порядок p = 5",
    "quadratic": "Метод нелинейных формул (квадратичный конгруэнтный)",
}


@dataclass
class Variant:
    journal: int
    column: int
    family: str
    modulus: int
    seed: int
    gamma: int
    gammas: list[int]
    increment: int
    beta: int
    probs: list[int]
    p_plus: int
    p_minus: int
    x: int
    dx_hundredths: int
    a: int
    b: int


@dataclass
class Step:
    n: int
    i: int
    alpha_star: int
    alpha2: str
    lines: list[str]


@dataclass
class Analysis:
    variant: Variant
    steps: list[Step]
    period_paragraphs: list[str]
    period: int | None
    tail: int | None
    code: str


@dataclass
class Options:
    name: str
    group: str
    dt_input: str
    outcomes: list[str]


@dataclass
class Block:
    kind: str
    text: str = ""
    title: str = ""
    lines: list[str] = field(default_factory=list)
    items: list[tuple[str, list[str]]] = field(default_factory=list)
    caption: str = ""
    columns: list[str] = field(default_factory=list)
    rows: list[list[str]] = field(default_factory=list)


def family_of(journal: int) -> str:
    rest = journal % 3
    if rest == 1:
        return "lemer"
    if rest == 2:
        return "linear"
    return "quadratic"


def variant_of(journal: int) -> Variant:
    if journal < 1 or journal > 33:
        raise ValueError("Номер в журнале должен быть от 1 до 33")
    column = (journal - 1) // 3
    probs = PROBS[column]
    if sum(probs) != 100:
        raise ValueError(f"Вероятности варианта {journal} не складываются в 1")
    p_plus, p_minus, x, dx = WALK[column]
    if p_plus + p_minus > 100:
        raise ValueError(f"Вероятности блуждания варианта {journal} больше 1")
    a, b = UNIFORM[column]
    gammas = [GAMMA_TABLE[(column + shift) % len(GAMMA_TABLE)] for shift in range(5)]
    return Variant(
        journal=journal,
        column=column,
        family=family_of(journal),
        modulus=M_TABLE[column],
        seed=SEED_TABLE[column],
        gamma=GAMMA_TABLE[column],
        gammas=gammas,
        increment=C_TABLE[column],
        beta=BETA_TABLE[column],
        probs=probs,
        p_plus=p_plus,
        p_minus=p_minus,
        x=x,
        dx_hundredths=dx,
        a=a,
        b=b,
    )


def comma_ratio(num: int, den: int, places: int) -> str:
    if den <= 0:
        raise ValueError("Знаменатель должен быть положительным")
    neg = num < 0
    magnitude = -num if neg else num
    if places == 0:
        q, r = divmod(magnitude, den)
        rounded = q + 1 if r * 2 >= den else q
        return f"{'-' if neg else ''}{rounded}"
    scale = 10**places
    q, r = divmod(magnitude * scale, den)
    rounded = q + 1 if r * 2 >= den else q
    whole, frac = divmod(rounded, scale)
    return f"{'-' if neg else ''}{whole},{frac:0{places}d}"


def format_hundredths(value: int) -> str:
    neg = value < 0
    amount = abs(round(value))
    whole, frac = divmod(amount, 100)
    sign = "-" if neg else ""
    if frac == 0:
        return f"{sign}{whole}"
    if frac % 10 == 0:
        return f"{sign}{whole},{frac // 10}"
    return f"{sign}{whole},{frac:02d}"


def group_int(number: int) -> str:
    sign = "-" if number < 0 else ""
    digits = str(abs(number))
    parts = [digits[max(0, i - 3) : i] for i in range(len(digits), 0, -3)]
    return sign + " ".join(reversed(parts))


def parse_decimal(text: str) -> float | None:
    cleaned = text.strip().replace(",", ".")
    if not cleaned:
        return None
    try:
        if cleaned[0] in "+-" and cleaned[1:].count(".") > 1:
            return None
        value = float(cleaned)
    except ValueError:
        return None
    if not math.isfinite(value):
        return None
    if any(ch not in "+-0123456789." for ch in cleaned):
        return None
    if cleaned.count(".") > 1:
        return None
    return value


def format_time(k: int, dt: float) -> str:
    scaled = k * dt * 1e8
    rounded = math.floor(scaled + 0.5) if scaled >= 0 else math.ceil(scaled - 0.5)
    value = rounded / 1e8
    return str(value).replace(".", ",")


def gcd(a: int, b: int) -> int:
    return math.gcd(a, b)


def mod_pow(base: int, exp: int, modulus: int) -> int:
    if modulus == 1:
        return 0
    return pow(base, exp, modulus)


def multiplicative_order(base: int, modulus: int) -> int | None:
    if modulus <= 0:
        return None
    if modulus == 1:
        return 1
    if gcd(base, modulus) != 1:
        return None
    value = 1
    step = base % modulus
    for t in range(1, modulus + 1):
        value = (value * step) % modulus
        if value == 1:
            return t
    return None


def factorize(number: int) -> list[tuple[int, int]]:
    factors: list[tuple[int, int]] = []
    rest = abs(number)
    divisor = 2
    while divisor * divisor <= rest:
        if rest % divisor == 0:
            power = 0
            while rest % divisor == 0:
                rest //= divisor
                power += 1
            factors.append((divisor, power))
        divisor += 1 if divisor == 2 else 2
    if rest > 1:
        factors.append((rest, 1))
    return factors


def format_factors(number: int) -> str:
    factors = factorize(number)
    if len(factors) == 1 and factors[0][1] == 1:
        return f"{number} простое"
    body = " · ".join(str(prime) if power == 1 else f"{prime}^{power}" for prime, power in factors)
    return f"{number} = {body}"


def cycle_length(start: int, nxt, limit: int) -> tuple[int, int]:
    seen = {start: 0}
    value = start
    for step in range(1, limit + 1):
        value = nxt(value)
        seen_at = seen.get(value)
        if seen_at is not None:
            return seen_at, step - seen_at
        seen[value] = step
    raise RuntimeError("Цикл датчика не найден")


def finish(alpha_star: int, modulus: int, index: int, lines: list[str], n: int) -> Step:
    lines.append(
        f"α_{index} = α*_{index} / M = {alpha_star} / {modulus} = "
        f"{comma_ratio(alpha_star, modulus, 6)} ≈ {comma_ratio(alpha_star, modulus, 2)}"
    )
    return Step(n, index, alpha_star, comma_ratio(alpha_star, modulus, 2), lines)


def mod_lines(z: int, modulus: int, index: int, head: list[str], n: int) -> Step:
    quot, alpha_star = divmod(z, modulus)
    lines = head + [
        f"[z / M] = [{z} / {modulus}] = {quot}",
        f"α*_{index} = z - M · [z / M] = {z} - {modulus} · {quot} = {z} - {modulus * quot} = {alpha_star}",
    ]
    return finish(alpha_star, modulus, index, lines, n)


def lemer_steps(variant: Variant) -> list[Step]:
    steps = []
    prev = variant.seed
    for n in range(1, 11):
        index = n + 1
        z = variant.gamma * prev
        step = mod_lines(
            z,
            variant.modulus,
            index,
            [
                f"α*_{index} = (γ · α*_{index - 1}) mod M",
                f"z = γ · α*_{index - 1} = {variant.gamma} · {prev} = {z}",
            ],
            n,
        )
        steps.append(step)
        prev = step.alpha_star
    return steps


def linear_steps(variant: Variant) -> list[Step]:
    history = {-1: variant.seed}
    steps = []
    for n in range(1, 11):
        index = n - 1
        lines = [
            f"α*_{index} = (γ1·α*_{index - 1} + γ2·α*_{index - 2} + γ3·α*_{index - 3} + "
            f"γ4·α*_{index - 4} + γ5·α*_{index - 5} + C) mod M"
        ]
        z = variant.increment
        for j in range(1, 6):
            lag = index - j
            prev = history.get(lag)
            if prev is None:
                lines.append(f"γ{j} · α*_{lag}: слагаемого нет, α*_{lag} ещё не вычислено")
                continue
            product = variant.gammas[j - 1] * prev
            z += product
            lines.append(f"γ{j} · α*_{lag} = {variant.gammas[j - 1]} · {prev} = {product}")
        lines.append(f"C = {variant.increment}")
        lines.append(f"z = {z}")
        step = mod_lines(z, variant.modulus, index, lines, n)
        history[index] = step.alpha_star
        steps.append(step)
    return steps


def quadratic_steps(variant: Variant) -> list[Step]:
    steps = []
    prev = variant.seed
    for n in range(1, 11):
        index = n - 1
        prev_index = index - 1
        square = prev * prev
        quad = variant.beta * square
        linear = variant.gamma * prev
        z = quad + linear + variant.increment
        step = mod_lines(
            z,
            variant.modulus,
            index,
            [
                f"α*_{index} = (β · (α*_{prev_index})² + γ · α*_{prev_index} + C) mod M",
                f"(α*_{prev_index})² = {prev}² = {square}",
                f"β · (α*_{prev_index})² = {variant.beta} · {square} = {quad}",
                f"γ · α*_{prev_index} = {variant.gamma} · {prev} = {linear}",
                f"C = {variant.increment}",
                f"z = {quad} + {linear} + {variant.increment} = {z}",
            ],
            n,
        )
        steps.append(step)
        prev = step.alpha_star
    return steps


def sensor_code(variant: Variant) -> str:
    if variant.family == "lemer":
        return (
            f"M = {variant.modulus}\n"
            f"gamma = {variant.gamma}\n"
            f"a = {variant.seed}  # α*_1, старт, в десятку не входит\n"
            "\n"
            "alpha_star = []\n"
            "for _ in range(10):\n"
            "    a = (gamma * a) % M\n"
            "    alpha_star.append(a)\n"
        )
    if variant.family == "linear":
        gammas = ", ".join(str(item) for item in variant.gammas)
        return (
            f"M = {variant.modulus}\n"
            f"C = {variant.increment}\n"
            f"gamma = [{gammas}]  # γ1…γ5\n"
            f"hist = {{-1: {variant.seed}}}\n"
            "\n"
            "def next_value(i):\n"
            "    z = C\n"
            "    for j in range(5):\n"
            "        prev = hist.get(i - 1 - j)\n"
            "        if prev is not None:\n"
            "            z += gamma[j] * prev\n"
            "    hist[i] = z % M\n"
            "    return hist[i]\n"
            "\n"
            "alpha_star = [next_value(i) for i in range(10)]\n"
        )
    return (
        f"M = {variant.modulus}\n"
        f"beta = {variant.beta}\n"
        f"gamma = {variant.gamma}\n"
        f"C = {variant.increment}\n"
        f"a = {variant.seed}  # α*_{{-1}}\n"
        "\n"
        "alpha_star = []\n"
        "for _ in range(10):\n"
        "    a = (beta * a * a + gamma * a + C) % M\n"
        "    alpha_star.append(a)\n"
    )


def period_text(variant: Variant, steps: list[Step]) -> tuple[list[str], int | None, int | None]:
    repeated = len({step.alpha_star for step in steps}) < len(steps)
    if variant.family == "linear":
        bound = variant.modulus**5 - 1
        states = variant.modulus**5
        repeat = "повтор уже есть, цикл короткий" if repeated else "повторов нет"
        return (
            [
                "Порядок датчика p = 5. Для линейного конгруэнтного метода в лекции берут оценку T ≤ M^p - 1.",
                f"M^5 - 1 = {group_int(bound)}.",
                "Состояние здесь - набор из пяти предыдущих вычетов. "
                f"Таких наборов M^5 = {group_int(states)}. При ненулевом C нулевой набор тоже достижим, "
                "поэтому период не длиннее M^5. Оценка из лекции чуть жёстче: T ≤ M^5 - 1.",
                "Перебором период не ищется: M^5 для этого модуля слишком велико. "
                f"Среди первых десяти α* {repeat}.",
            ],
            None,
            None,
        )

    if variant.family == "lemer":
        nxt = lambda value: (variant.gamma * value) % variant.modulus
    else:
        nxt = lambda value: (variant.beta * value * value + variant.gamma * value + variant.increment) % variant.modulus
    tail, period = cycle_length(variant.seed, nxt, variant.modulus + 1)

    if variant.family == "quadratic":
        cycle_line = (
            f"Старт уже лежит на цикле. Период повторения датчика T = {period}."
            if tail == 0
            else f"Первые {tail} состояний, считая старт, в цикл не входят. Дальше последовательность повторяется каждые {period} шагов."
        )
        return (
            [
                f"Квадратичный датчик хранит одно число по модулю M. Разных состояний не больше M = {variant.modulus}, значит период не больше {variant.modulus}.",
                f"Прогон от старта α*_{{-1}} = {variant.seed}: предпериод {tail}, длина цикла {period}.",
                cycle_line,
                f"Разложение модуля: {format_factors(variant.modulus)}.",
            ],
            period,
            tail,
        )

    d_gamma = gcd(variant.gamma, variant.modulus)
    d_seed = gcd(variant.seed, variant.modulus)
    modulus = variant.modulus // d_seed
    paragraphs = [
        f"Верхняя оценка мультипликативного датчика: T ≤ M - 1 = {variant.modulus - 1}. Столько ненулевых остатков по модулю M.",
        f"Разложение модуля: {format_factors(variant.modulus)}.",
        f"gcd(γ, M) = {d_gamma}. gcd(α*_1, M) = {d_seed}. M' = M / gcd(α*_1, M) = {modulus}.",
    ]
    if gcd(variant.gamma, modulus) == 1:
        order = multiplicative_order(variant.gamma, modulus)
        if order is None:
            paragraphs.append(f"Порядок γ по модулю M' найти не удалось. Период взят прогоном: предпериод {tail}, цикл {period}.")
        else:
            check = mod_pow(variant.gamma, order, modulus)
            paragraphs.append(
                "Поскольку γ взаимно прост с M', возврат к старту наступает при наименьшем T > 0, "
                "для которого γ^T ≡ 1 (mod M'). Это порядок γ по модулю M'."
            )
            paragraphs.append(f"Порядок T = {order}. Проверка возведением в степень: γ^T mod M' = {check}.")
            minimal = all(mod_pow(variant.gamma, order // prime, modulus) != 1 for prime, _power in factorize(order))
            paragraphs.append(
                "Для каждого простого делителя T степень γ^(T/p) не сравнима с 1 по модулю M', значит порядок не завышен."
                if minimal
                else "Проверка делителей порядка не сошлась, в отчёт берётся прогон состояний."
            )
            if order == period and tail == 0:
                paragraphs.append(f"Прогон состояний дал тот же результат: предпериод 0, период повторения T = {period}.")
            else:
                paragraphs.append(
                    f"Прогон состояний: предпериод {tail}, цикл {period}. В отчёт взят прогон: он смотрит на фактическую последовательность."
                )
            if order == variant.modulus - 1:
                paragraphs.append("Порядок совпал с M - 1, значит γ первообразный корень по модулю M, а период полный.")
    else:
        paragraphs.append(
            f"gcd(γ, M') = {gcd(variant.gamma, modulus)}, степень γ к 1 по модулю M' не возвращается. "
            f"Период взят прогоном: предпериод {tail}, длина цикла {period}."
        )
    return paragraphs, period, tail


def analyze(journal: int) -> Analysis:
    variant = variant_of(journal)
    if variant.family == "lemer":
        steps = lemer_steps(variant)
    elif variant.family == "linear":
        steps = linear_steps(variant)
    else:
        steps = quadratic_steps(variant)
    paragraphs, period, tail = period_text(variant, steps)
    return Analysis(variant, steps, paragraphs, period, tail, sensor_code(variant))


def outcome_at(options: Options, index: int) -> str:
    if index < len(options.outcomes) and options.outcomes[index].strip():
        return options.outcomes[index].strip()
    return str(index + 1)


def blank(value: str, width: int) -> str:
    text = value.strip()
    return text or "_" * width


def stage1_data(variant: Variant) -> list[str]:
    if variant.family == "lemer":
        return [
            f"Метод: {FAMILY_TITLE['lemer']}.",
            f"M = {variant.modulus}.",
            f"γ = {variant.gamma}.",
            f"Старт α*_1 = {variant.seed}.",
            f"Номер в журнале {variant.journal}, столбец таблиц {variant.column + 1}.",
        ]
    if variant.family == "linear":
        gammas = ", ".join(f"γ{index + 1} = {value}" for index, value in enumerate(variant.gammas))
        return [
            f"Метод: {FAMILY_TITLE['linear']}.",
            f"M = {variant.modulus}, C = {variant.increment}, p = 5.",
            f"Старт α*_{{-1}} = {variant.seed}.",
            gammas + ".",
            f"Номер в журнале {variant.journal}, столбец таблиц {variant.column + 1}.",
        ]
    return [
        f"Метод: {FAMILY_TITLE['quadratic']}.",
        f"M = {variant.modulus}, C = {variant.increment}.",
        f"Старт α*_{{-1}} = {variant.seed}.",
        f"γ = {variant.gamma}, β = {variant.beta}.",
        f"Номер в журнале {variant.journal}, столбец таблиц {variant.column + 1}.",
    ]


def formula_note(variant: Variant) -> str:
    if variant.family == "linear":
        return (
            "В таблице дан только один старт, α*_{-1}. Слагаемое с ещё не вычисленным α* в сумму не входит: "
            "задание прямо говорит добавлять остальные слагаемые по мере вычисления."
        )
    if variant.family == "quadratic":
        return (
            "β стоит при квадрате предыдущего значения, γ при первой степени. "
            "Так γ остаётся множителем при α*, как в алгоритме Лемера, а β задаёт квадратичную добавку."
        )
    return "Старт α*_1 в десятку не входит. Датчик выдаёт числа, которые уже прошли через формулу: первое из них имеет индекс i = 2."


def formulas(variant: Variant) -> list[str]:
    common = "(z) mod M = z - M · [z / M], скобки [ ] означают целую часть. α_i = α*_i / M."
    if variant.family == "lemer":
        return ["α*_i = (γ · α*_{i-1}) mod M.", common]
    if variant.family == "linear":
        return ["α*_i = (γ1·α*_{i-1} + γ2·α*_{i-2} + γ3·α*_{i-3} + γ4·α*_{i-4} + γ5·α*_{i-5} + C) mod M.", common]
    return ["α*_i = (β · (α*_{i-1})² + γ · α*_{i-1} + C) mod M.", common]


def conclude_sensor(analysis: Analysis) -> str:
    variant = analysis.variant
    listed = ", ".join(step.alpha2 for step in analysis.steps)
    unique = len({step.alpha_star for step in analysis.steps})
    repeats = "нет" if unique == len(analysis.steps) else str(len(analysis.steps) - unique)
    head = f"Десять значений α: {listed}. Все лежат на [0, 1). Повторов среди α* {repeats}."
    if variant.family == "linear":
        return f"{head} Точный период для p = 5 перебором не получен. В отчёт идёт оценка T ≤ M^5 - 1 = {group_int(variant.modulus**5 - 1)}."
    if variant.family == "quadratic":
        return (
            f"{head} Прогон дал цикл длины {analysis.period}, предпериод {analysis.tail}. "
            f"Это и есть период повторения: длиннее M = {variant.modulus} он быть не может, состояний всего M."
        )
    full = analysis.period == variant.modulus - 1
    tail_note = (
        "Предпериода нет, старт уже на цикле."
        if analysis.tail == 0
        else f"Предпериод {analysis.tail}: старт в цикл не входит, дальше последовательность повторяется."
    )
    reach = (
        "Оценка M - 1 достигнута, датчик пробегает все ненулевые остатки."
        if full
        else f"До оценки M - 1 = {variant.modulus - 1} период не доходит."
    )
    return f"{head} Период повторения T = {analysis.period}. {tail_note} {reach}"


def pick_discrete(alpha_star: int, modulus: int, probs: list[int]) -> int:
    cum = 0
    left = alpha_star * 100
    for k, prob in enumerate(probs):
        cum += prob
        if left < cum * modulus:
            return k
    return len(probs) - 1


def discrete_lines(step: Step, analysis: Analysis, options: Options) -> list[str]:
    modulus = analysis.variant.modulus
    left = step.alpha_star * 100
    lines = [
        f"Берётся α*_{step.i} = {step.alpha_star}, α_{step.i} ≈ {step.alpha2}. С порогами сравнивается точное α, не округление.",
        f"α* · 100 = {step.alpha_star} · 100 = {left}.",
    ]
    cum = 0
    for k, prob in enumerate(analysis.variant.probs):
        cum += prob
        right = cum * modulus
        hit = left < right
        answer = "да" if hit else "нет"
        lines.append(f"Порог «{outcome_at(options, k)}», F = {format_hundredths(cum)}: {cum} · M = {right}. {left} < {right}? {answer}")
        if hit:
            lines.append(f"ξ = {outcome_at(options, k)}.")
            return lines
    lines.append(f"ξ = {outcome_at(options, len(analysis.variant.probs) - 1)}.")
    return lines


def pick_walk(alpha_star: int, modulus: int, p_plus: int, p_minus: int) -> int:
    left = alpha_star * 100
    if left < p_plus * modulus:
        return 1
    if left < (p_plus + p_minus) * modulus:
        return -1
    return 0


def move_text(move: int, dx_hundredths: int) -> str:
    if move == 0:
        return "0"
    magnitude = format_hundredths(dx_hundredths)
    return f"+{magnitude}" if move > 0 else f"-{magnitude}"


def min_max(values: list[str]) -> tuple[str, str]:
    def as_number(value: str) -> float:
        return float(value.replace(",", "."))

    low = high = values[0]
    for value in values:
        if as_number(value) < as_number(low):
            low = value
        if as_number(value) > as_number(high):
            high = value
    return low, high


def paragraph(text: str) -> Block:
    return Block("p", text=text)


def heading(level: str, text: str) -> Block:
    return Block(level, text=text)


def stage2(analysis: Analysis, options: Options) -> list[Block]:
    variant = analysis.variant
    steps = analysis.steps
    blocks = [
        heading("h2", "Этап 2. Моделирование случайных чисел"),
        heading("h3", "Тема и цель"),
    ]
    if variant.family == "lemer":
        labels = [outcome_at(options, pick_discrete(step.alpha_star, variant.modulus, variant.probs)) for step in steps]
        seen = list(dict.fromkeys(labels))
        probs = ", ".join(f"p{index + 1} = {format_hundredths(item)}" for index, item in enumerate(variant.probs))
        names = ", ".join(outcome_at(options, index) for index in range(6))
        quoted = ", ".join(repr(outcome_at(options, index)) for index in range(6))
        blocks.extend(
            [
                paragraph("Тема: моделирование дискретной случайной величины с заданным распределением."),
                paragraph(
                    "Цель: по десяти значениям базовой случайной величины получить десять значений дискретной величины. "
                    "Правило то же, что в примере с функцией распределения: α попадает в промежуток [F_{k-1}, F_k), и тогда ξ принимает k-й исход."
                ),
                heading("h3", "Исходные данные"),
                paragraph(f"Вероятности номера {variant.journal}: {probs}. Сумма равна 1."),
                paragraph(f"В методичке заданы только вероятности p1…p6. Исход с вероятностью pk обозначен «{names}»."),
                heading("h3", "Расчётные формулы"),
                paragraph("F_0 = 0, F_k = p1 + … + pk. ξ равно исходу k, когда F_{k-1} ≤ α < F_k."),
                paragraph("α берётся из этапа 1, по порядку. Сравнение целое: α* · 100 < F·100 · M. Округление α до двух знаков на выбор исхода не влияет."),
                heading("h3", "Получение первых трёх значений"),
                paragraph("Ниже первые три значения. Для каждого видно, какой порог впервые оказался выше α."),
                Block(
                    "steps",
                    items=[(f"Значение {step.n}, индекс i = {step.i}", discrete_lines(step, analysis, options)) for step in steps[:3]],
                ),
                heading("h3", "Первые 10 значений"),
                Block(
                    "table",
                    caption="Дискретная величина по десяти α",
                    columns=["№", "i", "α*", "α", "ξ"],
                    rows=[[str(step.n), str(step.i), str(step.alpha_star), step.alpha2, labels[index]] for index, step in enumerate(steps)],
                ),
                heading("h3", "Описание модели"),
                Block(
                    "code",
                    text=(
                        f"probs = {variant.probs}  # сотые доли\n"
                        f"labels = [{quoted}]\n"
                        f"M = {variant.modulus}\n"
                        "\n"
                        "def discrete(alpha_star):\n"
                        "    cum = 0\n"
                        "    for k, prob in enumerate(probs):\n"
                        "        cum += prob\n"
                        "        if alpha_star * 100 < cum * M:\n"
                        "            return labels[k]\n"
                        "    return labels[-1]\n"
                    ),
                ),
                heading("h3", "Выводы"),
                paragraph(
                    f"Десять исходов: {', '.join(labels)}. Встретились {', '.join(seen)}. "
                    "Короткая выборка не обязана повторить вероятности таблицы, она только показывает работу обратного преобразования."
                ),
            ]
        )
        return blocks

    if variant.family == "linear":
        dt = parse_decimal(options.dt_input)
        p0 = 100 - variant.p_plus - variant.p_minus
        pos = variant.x * 100
        rows = []
        detail = []
        positions = []
        for index, step in enumerate(steps):
            move = pick_walk(step.alpha_star, variant.modulus, variant.p_plus, variant.p_minus)
            pos += move * variant.dx_hundredths
            place = comma_ratio(pos, 100, 2)
            positions.append(place)
            time = "не задано" if dt is None else format_time(index + 1, dt)
            rows.append([str(index + 1), time, str(step.alpha_star), step.alpha2, move_text(move, variant.dx_hundredths), place])
            if index < 3:
                left = step.alpha_star * 100
                right_plus = variant.p_plus * variant.modulus
                right_both = (variant.p_plus + variant.p_minus) * variant.modulus
                word = "вправо" if move == 1 else "влево" if move == -1 else "на месте"
                detail.append(
                    (
                        f"Шаг {index + 1}, t = {time}",
                        [
                            f"α*_{step.i} = {step.alpha_star}, α ≈ {step.alpha2}.",
                            f"α* · 100 = {left}.",
                            f"Порог вправо: p+ · M = {variant.p_plus} · {variant.modulus} = {right_plus}. {left} < {right_plus}? {'да' if left < right_plus else 'нет'}",
                            f"Порог влево: (p+ + p-) · M = {variant.p_plus + variant.p_minus} · {variant.modulus} = {right_both}. {left} < {right_both}? {'да' if left < right_both else 'нет'}",
                            f"Шаг {word}, приращение {move_text(move, variant.dx_hundredths)}.",
                            f"ξ = {place}.",
                        ],
                    )
                )
        start = format_hundredths(variant.x * 100)
        dt_phrase = "Δt не число, отметки времени пустые." if dt is None else f"В расчёте принято Δt = {options.dt_input.strip()}."
        blocks.extend(
            [
                paragraph("Тема: моделирование случайного блуждания по прямой."),
                paragraph("Цель: получить десять положений точки. На каждом шаге дискретная величина с тремя исходами сдвигает точку на +Δx, на -Δx или оставляет на месте."),
                heading("h3", "Исходные данные"),
                paragraph(f"p+ = {format_hundredths(variant.p_plus)}, p- = {format_hundredths(variant.p_minus)}, p0 = 1 - p+ - p- = {format_hundredths(p0)}."),
                paragraph(f"Старт x = {variant.x}, шаг Δx = {format_hundredths(variant.dx_hundredths)} условных единиц. {dt_phrase} Δt двигает только часы, на координату не влияет."),
                heading("h3", "Расчётные формулы"),
                paragraph("ξ_0 = x. Дальше по α из этапа 1: ξ := ξ + Δx при α < p+, ξ := ξ - Δx при p+ ≤ α < p+ + p-, иначе ξ не меняется."),
                paragraph(f"До первого шага ξ_0 = {start}. Десять значений в таблице - это положения после шагов, не включая старт."),
                heading("h3", "Получение первых трёх значений"),
                Block("steps", items=detail),
                heading("h3", "Первые 10 значений"),
                Block("table", caption="Блуждание по десяти α", columns=["№", "t", "α*", "α", "приращение", "ξ"], rows=rows),
                heading("h3", "Описание модели"),
                Block(
                    "code",
                    text=(
                        f"p_plus = {variant.p_plus}\n"
                        f"p_minus = {variant.p_minus}\n"
                        f"dx = {variant.dx_hundredths}  # сотые условной единицы\n"
                        f"M = {variant.modulus}\n"
                        f"pos = {variant.x * 100}\n"
                        "\n"
                        "def walk(alpha_star):\n"
                        "    global pos\n"
                        "    left = alpha_star * 100\n"
                        "    if left < p_plus * M:\n"
                        "        pos += dx\n"
                        "    elif left < (p_plus + p_minus) * M:\n"
                        "        pos -= dx\n"
                        "    return pos\n"
                    ),
                ),
                heading("h3", "Выводы"),
                paragraph(
                    f"Старт {start}. После десяти шагов точка в {positions[-1]}. "
                    f"Смещение {comma_ratio(pos - variant.x * 100, 100, 2)}. "
                    f"Приращения выбирались с вероятностями {format_hundredths(variant.p_plus)}, "
                    f"{format_hundredths(variant.p_minus)} и {format_hundredths(p0)}."
                ),
            ]
        )
        return blocks

    span = variant.b - variant.a
    values = [comma_ratio(variant.a * variant.modulus + span * step.alpha_star, variant.modulus, 2) for step in steps]
    low, high = min_max(values)
    items = []
    for step in steps[:3]:
        product = span * step.alpha_star
        base = variant.a * variant.modulus
        num = base + product
        items.append(
            (
                f"Значение {step.n}, индекс i = {step.i}",
                [
                    f"α*_{step.i} = {step.alpha_star}, α_{step.i} ≈ {step.alpha2}.",
                    f"ξ = {variant.a} + ({variant.b} - {variant.a}) · {step.alpha_star} / {variant.modulus}",
                    f"ξ = {variant.a} + {span} · {step.alpha_star} / {variant.modulus}",
                    f"ξ = ({base} + {product}) / {variant.modulus}",
                    f"ξ = {num} / {variant.modulus} = {comma_ratio(num, variant.modulus, 6)} ≈ {comma_ratio(num, variant.modulus, 2)}",
                ],
            )
        )
    blocks.extend(
        [
            paragraph("Тема: непрерывная случайная величина с равномерным законом, метод обратной функции."),
            paragraph("Цель: десять значений α с этапа 1 перевести в десять значений величины, равномерной на [a, b]."),
            heading("h3", "Исходные данные"),
            paragraph(f"a = {variant.a}, b = {variant.b}. α - те же десять чисел, что в таблице этапа 1."),
            heading("h3", "Расчётные формулы"),
            paragraph("F(x) = 0 при x < a, (x - a) / (b - a) при a ≤ x < b, 1 при x ≥ b."),
            paragraph("Обратная функция: ξ = F^{-1}(α) = a + (b - a) · α = a + (b - a) · α* / M."),
            paragraph("Деление выполняется по целым α* и M, до двух знаков округляется уже готовое ξ."),
            heading("h3", "Получение первых трёх значений"),
            Block("steps", items=items),
            heading("h3", "Первые 10 значений"),
            Block(
                "table",
                caption="Равномерная величина на отрезке",
                columns=["№", "i", "α*", "α", "ξ"],
                rows=[[str(step.n), str(step.i), str(step.alpha_star), step.alpha2, values[index]] for index, step in enumerate(steps)],
            ),
            heading("h3", "Описание модели"),
            Block(
                "code",
                text=(
                    f"a = {variant.a}\n"
                    f"b = {variant.b}\n"
                    f"M = {variant.modulus}\n"
                    "\n"
                    "def uniform(alpha_star):\n"
                    "    return a * M + (b - a) * alpha_star  # ξ = это число / M\n"
                ),
            ),
            heading("h3", "Выводы"),
            paragraph(
                f"Обратная функция ξ = {variant.a} + {span}·α перевела выборку на отрезок [{variant.a}, {variant.b}]. "
                f"После округления до двух знаков значения идут от {low} до {high}. "
                "Точное ξ до округления всегда удовлетворяет a ≤ ξ < b, потому что 0 ≤ α < 1."
            ),
        ]
    )
    return blocks


def build_report(analysis: Analysis, options: Options) -> list[Block]:
    variant = analysis.variant
    stage_title = {
        "lemer": "дискретная величина",
        "linear": "случайное блуждание",
        "quadratic": "равномерная непрерывная величина",
    }[variant.family]
    blocks = [
        heading("h2", "Этап 1. Моделирование программных датчиков базовой случайной величины"),
        heading("h3", "Тема и цель"),
        paragraph(f"Тема: {FAMILY_TITLE[variant.family]}."),
        paragraph("Цель: собрать программный датчик базовой случайной величины, получить первые десять значений и посчитать период повторения."),
        heading("h3", "Исходные данные"),
        *[paragraph(text) for text in stage1_data(variant)],
        paragraph("В таблицах α записано с двумя знаками после запятой. Цепочка α* идёт в целых. Округлённое α обратно в датчик не подставляется."),
        heading("h3", "Расчётные формулы"),
        *[paragraph(text) for text in formulas(variant)],
        paragraph(formula_note(variant)),
        heading("h3", "Получение первых трёх значений"),
        paragraph("Ниже расчёт первых трёх значений: произведение, целая часть и остаток."),
        Block("steps", items=[(f"Значение {step.n}, индекс i = {step.i}", step.lines) for step in analysis.steps[:3]]),
        heading("h3", "Первые 10 значений"),
        Block(
            "table",
            caption="Базовая случайная величина",
            columns=["№", "i", "α*", "α"],
            rows=[[str(step.n), str(step.i), str(step.alpha_star), step.alpha2] for step in analysis.steps],
        ),
        heading("h3", "Описание модели"),
        Block("code", text=analysis.code),
        heading("h3", "Период повторения"),
        *[paragraph(text) for text in analysis.period_paragraphs],
        heading("h3", "Выводы"),
        paragraph(conclude_sensor(analysis)),
        *stage2(analysis, options),
    ]
    return [
        Block("title", text="Лабораторная работа № 2"),
        Block("subtitle", text="Моделирование на ЭВМ случайных чисел"),
        Block(
            "meta",
            lines=[
                f"Студент: {blank(options.name, 32)}",
                f"Группа: {blank(options.group, 24)}",
                f"Номер в журнале: {variant.journal}",
                f"Этап 1: {FAMILY_TITLE[variant.family]}. Этап 2: {stage_title}.",
            ],
        ),
        *blocks,
    ]


_MD_ESCAPE = str.maketrans({"\\": "\\\\", "`": "\\`", "*": "\\*", "_": "\\_", "[": "\\[", "]": "\\]"})


def md_inline(text: str) -> str:
    return text.translate(_MD_ESCAPE)


def md_cell(text: str) -> str:
    return md_inline(text).replace("|", "\\|")


def render_table(columns: list[str], rows: list[list[str]]) -> str:
    head = "| " + " | ".join(md_cell(column) for column in columns) + " |"
    rule = "| " + " | ".join("---" for _ in columns) + " |"
    body = ["| " + " | ".join(md_cell(cell) for cell in row) + " |" for row in rows]
    return "\n".join([head, rule, *body])


def render(blocks: list[Block]) -> str:
    lines: list[str] = []
    for block in blocks:
        if block.kind == "title":
            lines.extend([f"# {md_inline(block.text)}", ""])
        elif block.kind == "subtitle":
            lines.extend([f"**{md_inline(block.text)}**", ""])
        elif block.kind == "meta":
            lines.extend(f"- {md_inline(item)}" for item in block.lines)
            lines.append("")
        elif block.kind == "h2":
            lines.extend([f"## {md_inline(block.text)}", ""])
        elif block.kind == "h3":
            lines.extend([f"### {md_inline(block.text)}", ""])
        elif block.kind == "p":
            lines.extend([md_inline(block.text), ""])
        elif block.kind == "steps":
            for title, step_lines in block.items:
                lines.extend([f"#### {md_inline(title)}", "", "```text", *step_lines, "```", ""])
        elif block.kind == "table":
            lines.extend([f"**{md_inline(block.caption)}**", "", render_table(block.columns, block.rows), ""])
        elif block.kind == "code":
            lines.extend(["```python", block.text.rstrip("\n"), "```", ""])
        else:
            raise ValueError(f"Неизвестный блок отчёта: {block.kind}")
    return "\n".join(lines).rstrip() + "\n"


def output_path(journal: int, explicit: str | None) -> Path:
    if not explicit:
        return Path(f"otchet-{journal}.md")
    path = Path(explicit)
    if path.suffix.lower() == ".md":
        return path
    if path.suffix:
        return path.with_suffix(".md")
    return path.with_suffix(".md")


def write_report(path: Path, text: str) -> None:
    if path.parent != Path("."):
        path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def report_text(journal: int, options: Options) -> str:
    return render(build_report(analyze(journal), options))


def run_check() -> None:
    lemer = analyze(1)
    modulus, gamma, seed = 108741, 32771, 64953
    prev = seed
    if lemer.steps[0].i != 2:
        raise AssertionError("индекс Лемера")
    for step in lemer.steps:
        prev = (gamma * prev) % modulus
        if step.alpha_star != prev:
            raise AssertionError("цепочка Лемера")
    if lemer.tail != 0:
        raise AssertionError("предпериод Лемера")

    linear = analyze(2)
    first = (32771 * 64953 + 9756) % 108741
    second = (32771 * first + 68938 * 64953 + 9756) % 108741
    if linear.steps[0].i != 0 or linear.steps[0].alpha_star != first:
        raise AssertionError(f"линейный первый: {linear.steps[0].alpha_star}")
    if linear.steps[1].alpha_star != second:
        raise AssertionError(f"линейный второй: {linear.steps[1].alpha_star}")
    if linear.period is not None:
        raise AssertionError("у линейного датчика в отчёте оценка, не перебор")

    quadratic = analyze(3)
    quad_first = (14638 * 64953 * 64953 + 32771 * 64953 + 9756) % 108741
    if quadratic.steps[0].i != 0 or quadratic.steps[0].alpha_star != quad_first:
        raise AssertionError(f"квадратичный первый: {quadratic.steps[0].alpha_star}")

    for journal in range(1, 34):
        analysis = analyze(journal)
        if len(analysis.steps) != 10:
            raise AssertionError(f"длина {journal}")
        for step in analysis.steps:
            if not 0 <= step.alpha_star < analysis.variant.modulus:
                raise AssertionError(f"диапазон {journal}")
            if len(step.alpha2.split(",")[-1]) != 2:
                raise AssertionError(f"округление {step.alpha2}")
        options = Options("Проверка", "1", "1", ["1", "2", "3", "4", "5", "6"])
        blocks = build_report(analysis, options)
        tables = [block for block in blocks if block.kind == "table"]
        if len(tables) != 2 or any(len(table.rows) != 10 for table in tables):
            raise AssertionError(f"таблицы {journal}")
        if analysis.variant.family != "linear":
            if analysis.period is None or not 1 <= analysis.period <= analysis.variant.modulus:
                raise AssertionError(f"период {journal}")
        text = "\n".join(analysis.period_paragraphs)
        if "не сошлась" in text or "не удалось" in text:
            raise AssertionError(f"сбой периода {journal}: {text}")
        if analysis.variant.family == "lemer":
            reduced = analysis.variant.modulus // gcd(analysis.variant.seed, analysis.variant.modulus)
            if gcd(analysis.variant.gamma, reduced) == 1:
                if analysis.tail != 0 or "взят прогон" in text:
                    raise AssertionError(f"порядок и прогон разошлись {journal}")
            elif "прогоном" not in text:
                raise AssertionError(f"нет прогона при непростом множителе {journal}")

    labeled = build_report(lemer, Options("", "", "1,5", ["а", "б", "в", "г", "д", "е"]))
    discrete = next(block for block in labeled if block.kind == "table" and block.caption.startswith("Дискретная"))
    if any(row[4] not in "абвгде" for row in discrete.rows):
        raise AssertionError("подписи исходов")

    rendered = render(build_report(lemer, Options("Проверка", "1", "1", ["1", "2", "3", "4", "5", "6"])))
    if not rendered.startswith("# Лабораторная работа № 2\n"):
        raise AssertionError("заголовок markdown")
    if "## Этап 1" not in rendered or "```python\n" not in rendered or "| --- |" not in rendered:
        raise AssertionError("разметка markdown")
    if "α\\*\\_1" not in rendered or "78429" not in rendered:
        raise AssertionError("экранирование формул")
    if output_path(7, "otchet.txt") != Path("otchet.md"):
        raise AssertionError("txt не должен оставаться расширением отчёта")
    if output_path(7, None) != Path("otchet-7.md"):
        raise AssertionError("имя файла по умолчанию")
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "otchet-1.md"
        write_report(path, rendered)
        if path.read_text(encoding="utf-8") != rendered:
            raise AssertionError("запись markdown")

    print("Все 33 варианта сошлись.")
    for journal in (1, 2, 3, 16, 33):
        analysis = analyze(journal)
        period = "оценка" if analysis.period is None else str(analysis.period)
        tail = "-" if analysis.tail is None else str(analysis.tail)
        print(f"#{journal} {analysis.variant.family} α*={analysis.steps[0].alpha_star} α={analysis.steps[0].alpha2} T={period} хвост={tail}")


def ask(prompt: str) -> str:
    print(prompt, end="", file=sys.stderr, flush=True)
    return input()


def parse_outcomes(text: str) -> list[str]:
    parts = [part.strip() for part in text.split(",")]
    if len(parts) != 6 or any(not part for part in parts):
        raise ValueError("Нужны шесть подписей исходов через запятую, например 1,2,3,4,5,6")
    return parts


def fill_interactive(args: argparse.Namespace) -> argparse.Namespace:
    if args.journal is None:
        raw = ask("Номер в журнале (1-33): ")
        try:
            args.journal = int(raw.strip())
        except ValueError as error:
            raise ValueError("Номер в журнале должен быть от 1 до 33") from error
    if not args.name and sys.stdin.isatty():
        args.name = ask("Фамилия и инициалы, можно пусто: ").strip()
    if not args.group and sys.stdin.isatty():
        args.group = ask("Группа, можно пусто: ").strip()
    family = family_of(args.journal)
    if family == "lemer" and args.outcomes == "1,2,3,4,5,6" and sys.stdin.isatty():
        raw = ask("Подписи исходов через запятую [1,2,3,4,5,6]: ").strip()
        if raw:
            args.outcomes = raw
    if family == "linear" and args.dt is None and sys.stdin.isatty():
        raw = ask("Δt для блуждания [1]: ").strip()
        args.dt = raw or "1"
    if args.dt is None:
        args.dt = "1"
    if args.out is None and sys.stdin.isatty():
        raw = ask(f"Файл отчёта [otchet-{args.journal}.md]: ").strip()
        if raw:
            args.out = raw
    return args


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Лабораторная работа № 2. Датчики БСВ и СВ.")
    parser.add_argument("journal", nargs="?", type=int, help="номер в журнале, от 1 до 33")
    parser.add_argument("--name", default="", help="фамилия и инициалы")
    parser.add_argument("--group", default="", help="группа")
    parser.add_argument("--dt", default=None, help="шаг времени для блуждания, по умолчанию 1")
    parser.add_argument("--outcomes", default="1,2,3,4,5,6", help="шесть подписей исходов через запятую")
    parser.add_argument("-o", "--out", default=None, help="файл Markdown, по умолчанию otchet-N.md")
    parser.add_argument("--check", action="store_true", help="проверить расчёт всех 33 вариантов")
    args = parser.parse_args(argv)
    if args.check:
        run_check()
        return 0
    if args.journal is None and not sys.stdin.isatty():
        parser.print_help(sys.stderr)
        return 2
    try:
        args = fill_interactive(args)
        options = Options(args.name, args.group, args.dt, parse_outcomes(args.outcomes))
        path = output_path(args.journal, args.out)
        write_report(path, report_text(args.journal, options))
    except (ValueError, EOFError, OSError) as error:
        print(error, file=sys.stderr)
        return 2
    print(f"Отчёт записан в {path}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
