#!/usr/bin/env python3
"""Лабораторная работа: случайный лес и градиентный бустинг.

Датасет Titanic загружается через sklearn.datasets.fetch_openml
(OpenML, имя titanic, версия 1).

Чётный вариант методички — случайный лес.
Нечётный вариант — градиентный бустинг.
Оба варианта посчитаны на одном и том же разбиении.

Запуск из корня репозитория:
    python analysis/lab.py
    python analysis/lab.py --fast          # урезанная сетка, проверка контура
    python analysis/lab.py --from-results  # заново собрать текст и рисунки
"""

from __future__ import annotations

import argparse
import json
import re
import time
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn import __version__ as sklearn_version
from sklearn.compose import ColumnTransformer
from sklearn.datasets import fetch_openml
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.inspection import permutation_importance
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
    roc_curve,
)
from sklearn.model_selection import GridSearchCV, StratifiedKFold, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

ROOT = Path(__file__).resolve().parents[1]
RESULTS_PATH = ROOT / "data" / "results.json"
FIG_DIR = ROOT / "analysis" / "figures"
RANDOM_STATE = 42
TEST_SIZE = 0.2
CV_FOLDS = 5

NUMERIC = ["pclass", "age", "fare", "family_size"]
CATEGORICAL = ["sex", "embarked", "title", "deck"]
FEATURE_ORDER = NUMERIC + CATEGORICAL

TITLE_MAP = {
    "Mr": "Mr",
    "Mrs": "Mrs",
    "Miss": "Miss",
    "Master": "Master",
    "Ms": "Miss",
    "Mlle": "Miss",
    "Mme": "Mrs",
}

GROUP_LABELS = {
    "pclass": "Класс билета",
    "age": "Возраст",
    "fare": "Стоимость билета",
    "family_size": "Размер семьи",
    "sex": "Пол",
    "embarked": "Порт посадки",
    "title": "Обращение",
    "deck": "Палуба",
}

DETAIL_LABELS = {
    "pclass": "Класс билета",
    "age": "Возраст",
    "fare": "Стоимость билета",
    "family_size": "Размер семьи",
    "sex_female": "Пол: женский",
    "sex_male": "Пол: мужской",
    "embarked_C": "Порт: Шербур",
    "embarked_Q": "Порт: Квинстаун",
    "embarked_S": "Порт: Саутгемптон",
    "title_Master": "Обращение: Master",
    "title_Miss": "Обращение: Miss",
    "title_Mr": "Обращение: Mr",
    "title_Mrs": "Обращение: Mrs",
    "title_Rare": "Обращение: иное",
    "deck_A": "Палуба A",
    "deck_B": "Палуба B",
    "deck_C": "Палуба C",
    "deck_D": "Палуба D",
    "deck_E": "Палуба E",
    "deck_F": "Палуба F",
    "deck_G": "Палуба G",
    "deck_Missing": "Палуба неизвестна",
}

MISSING_LABELS = {
    "pclass": "Класс билета",
    "survived": "Выжил",
    "name": "Имя",
    "sex": "Пол",
    "age": "Возраст",
    "sibsp": "Братья, сёстры, супруги",
    "parch": "Родители и дети",
    "ticket": "Номер билета",
    "fare": "Стоимость билета",
    "cabin": "Каюта",
    "embarked": "Порт посадки",
    "boat": "Шлюпка",
    "body": "Номер тела",
    "home.dest": "Пункт назначения",
}

SEX_LABELS = {"female": "Женщины", "male": "Мужчины"}
EMBARKED_LABELS = {
    "C": "Шербур",
    "Q": "Квинстаун",
    "S": "Саутгемптон",
}
TITLE_ORDER = ["Master", "Miss", "Mrs", "Mr", "Rare"]
DECK_ORDER = list("ABCDEFG") + ["Missing"]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--fast",
        action="store_true",
        help="Короткая сетка, чтобы проверить сценарий без полного перебора",
    )
    parser.add_argument(
        "--from-results",
        action="store_true",
        help="Пересобрать текст и рисунки из data/results.json, без обучения",
    )
    return parser.parse_args()


def to_jsonable(value):
    if isinstance(value, dict):
        return {str(key): to_jsonable(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [to_jsonable(item) for item in value]
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, np.floating):
        number = float(value)
        return None if np.isnan(number) else number
    if isinstance(value, np.integer):
        return int(value)
    if isinstance(value, float):
        return None if np.isnan(value) else value
    if isinstance(value, (str, int, bool)) or value is None:
        return value
    return value


def pct(value: float) -> str:
    return f"{value * 100:.1f}".replace(".", ",") + "%"


def num(value: float) -> str:
    return f"{value:.3f}".replace(".", ",")


def rate_text(value: float) -> str:
    text = f"{float(value):.3f}".rstrip("0").rstrip(".")
    return text.replace(".", ",")


def ru_form(count: int, one: str, few: str, many: str) -> str:
    number = abs(int(count))
    tail = number % 10
    hundred = number % 100
    if tail == 1 and hundred != 11:
        return one
    if tail in (2, 3, 4) and hundred not in (12, 13, 14):
        return few
    return many


def load_raw() -> pd.DataFrame:
    bunch = fetch_openml(
        name="titanic",
        version=1,
        as_frame=True,
        parser="liac-arff",
    )
    frame = bunch.frame.copy()
    expected = {
        "pclass",
        "survived",
        "name",
        "sex",
        "age",
        "sibsp",
        "parch",
        "ticket",
        "fare",
        "cabin",
        "embarked",
        "boat",
        "body",
        "home.dest",
    }
    missing = expected.difference(frame.columns)
    if missing:
        raise RuntimeError(f"В выгрузке OpenML нет столбцов: {sorted(missing)}")
    return frame


def deck_of(value) -> str:
    if value is None or (isinstance(value, float) and np.isnan(value)):
        return "Missing"
    text = str(value).strip()
    if not text or text.lower() == "nan":
        return "Missing"
    letter = text[0].upper()
    if letter in "ABCDEFG":
        return letter
    return "Missing"


def map_title(value) -> str:
    if not isinstance(value, str):
        return "Rare"
    return TITLE_MAP.get(value.strip(), "Rare")


def prepare(raw: pd.DataFrame) -> tuple[pd.DataFrame, np.ndarray, pd.Series]:
    survived = raw["survived"].astype(str)
    if not set(survived.unique()).issubset({"0", "1"}):
        raise RuntimeError(f"Неожиданные метки survived: {sorted(survived.unique())}")
    y = survived.astype(int).to_numpy()

    extracted = raw["name"].str.extract(r",\s*([^.]+)\.", expand=False)
    title = extracted.map(map_title)
    embarked = raw["embarked"].astype("object")
    embarked = embarked.where(pd.notna(embarked), np.nan)

    frame = pd.DataFrame(
        {
            "pclass": raw["pclass"].astype(float),
            "age": raw["age"].astype(float),
            "fare": raw["fare"].astype(float),
            "family_size": raw["sibsp"].astype(float) + raw["parch"].astype(float) + 1.0,
            "sex": raw["sex"].astype(str),
            "embarked": embarked,
            "title": title.astype(str),
            "deck": raw["cabin"].map(deck_of).astype(str),
        }
    )
    if list(frame.columns) != FEATURE_ORDER:
        raise RuntimeError("Порядок признаков разъехался с FEATURE_ORDER")
    return frame, y, extracted


def plain_value(value):
    if value is None or pd.isna(value):
        return None
    if isinstance(value, (np.integer, int)):
        return int(value)
    if isinstance(value, (np.floating, float)):
        return float(value)
    return str(value)


def rate_rows(frame: pd.DataFrame, column: str, label_of) -> list[dict]:
    rows = []
    for key, part in frame.groupby(column, dropna=False):
        value = plain_value(key)
        rows.append(
            {
                "value": value,
                "label": label_of(value),
                "count": int(len(part)),
                "survived_rate": float(part["y"].mean()),
            }
        )
    return rows


def build_eda(raw: pd.DataFrame, frame: pd.DataFrame, y: np.ndarray, titles: pd.Series) -> dict:
    total = len(raw)
    missing_rows = []
    for column in raw.columns:
        missing = int(raw[column].isna().sum())
        missing_rows.append(
            {
                "feature": column,
                "label": MISSING_LABELS.get(column, column),
                "missing": missing,
                "pct": missing / total,
            }
        )
    missing_rows.sort(key=lambda row: row["pct"], reverse=True)

    eda = frame.copy()
    eda["pclass"] = eda["pclass"].astype(int)
    eda["y"] = y

    def identity_label(value):
        return "нет данных" if value is None else str(value)

    sex_rows = rate_rows(eda, "sex", lambda value: SEX_LABELS.get(value, identity_label(value)))
    pclass_rows = rate_rows(eda, "pclass", lambda value: f"{int(value)} класс")
    pclass_rows.sort(key=lambda row: row["value"])
    title_rows = rate_rows(eda, "title", identity_label)
    title_rows.sort(key=lambda row: TITLE_ORDER.index(row["label"]) if row["label"] in TITLE_ORDER else 99)
    deck_rows = rate_rows(eda, "deck", lambda value: "не указана" if value == "Missing" else f"палуба {value}")
    deck_rows.sort(key=lambda row: DECK_ORDER.index(row["value"]) if row["value"] in DECK_ORDER else 99)
    embarked_rows = rate_rows(
        eda.dropna(subset=["embarked"]),
        "embarked",
        lambda value: EMBARKED_LABELS.get(value, identity_label(value)),
    )

    age_labels = ["0–5", "6–12", "13–18", "19–30", "31–45", "46–60", "61–80"]
    age_bin = pd.cut(
        eda["age"],
        bins=[-0.01, 5, 12, 18, 30, 45, 60, 80],
        labels=age_labels,
    )
    age_rows = []
    for label in age_labels:
        part = eda.loc[age_bin == label]
        age_rows.append(
            {
                "value": label,
                "label": label + " лет",
                "count": int(len(part)),
                "survived_rate": float(part["y"].mean()) if len(part) else None,
            }
        )
    unknown_age = eda.loc[eda["age"].isna()]
    age_rows.append(
        {
            "value": "missing",
            "label": "возраст не указан",
            "count": int(len(unknown_age)),
            "survived_rate": float(unknown_age["y"].mean()) if len(unknown_age) else None,
        }
    )

    sex_pclass = []
    for pclass in (1, 2, 3):
        for sex in ("female", "male"):
            part = eda.loc[(eda["pclass"] == pclass) & (eda["sex"] == sex)]
            sex_pclass.append(
                {
                    "pclass": pclass,
                    "sex": sex,
                    "label": f"{SEX_LABELS[sex]}, {pclass} класс",
                    "count": int(len(part)),
                    "survived_rate": float(part["y"].mean()) if len(part) else None,
                }
            )

    known_deck = eda["deck"] != "Missing"
    title_counts = []
    raw_titles = titles.fillna("«нет точки в имени»")
    for raw_title, count in raw_titles.value_counts().items():
        key = str(raw_title)
        mapped = "Rare" if key == "«нет точки в имени»" else TITLE_MAP.get(key.strip(), "Rare")
        title_counts.append({"raw": key, "mapped": mapped, "count": int(count)})

    boat_known = raw["boat"].notna()
    body_known = raw["body"].notna()

    def slice_rate(mask: pd.Series) -> dict:
        picked = y[mask.to_numpy()]
        return {
            "count": int(mask.sum()),
            "survived": int(picked.sum()),
            "survived_rate": float(picked.mean()) if len(picked) else None,
        }

    fare_pclass_corr = float(frame[["fare", "pclass"]].corr().iloc[0, 1])

    return {
        "rows": int(total),
        "target_counts": {
            "died": int((y == 0).sum()),
            "survived": int((y == 1).sum()),
        },
        "missing": missing_rows,
        "zero_fare": int((frame["fare"].fillna(-1) == 0).sum()),
        "fare_pclass_corr": fare_pclass_corr,
        "leakage": {
            "boat_known": slice_rate(boat_known),
            "boat_unknown": slice_rate(~boat_known),
            "body_known": slice_rate(body_known),
            "body_unknown": slice_rate(~body_known),
        },
        "deck_summary": {
            "known_count": int(known_deck.sum()),
            "known_survived_rate": float(eda.loc[known_deck, "y"].mean()),
            "missing_count": int((~known_deck).sum()),
            "missing_survived_rate": float(eda.loc[~known_deck, "y"].mean()),
            "known_first_class_share": float((eda.loc[known_deck, "pclass"] == 1).mean()),
        },
        "rates": {
            "sex": sex_rows,
            "pclass": pclass_rows,
            "title": title_rows,
            "deck": deck_rows,
            "embarked": embarked_rows,
            "age_bins": age_rows,
            "sex_pclass": sex_pclass,
        },
        "title_map": title_counts,
    }


def make_preprocessor(scale: bool) -> ColumnTransformer:
    numeric_steps = [("imputer", SimpleImputer(strategy="median"))]
    if scale:
        numeric_steps.append(("scaler", StandardScaler()))
    numeric = Pipeline(numeric_steps)
    categorical = Pipeline(
        [
            ("imputer", SimpleImputer(strategy="most_frequent")),
            (
                "onehot",
                OneHotEncoder(handle_unknown="ignore", sparse_output=False),
            ),
        ]
    )
    return ColumnTransformer(
        transformers=[
            ("num", numeric, NUMERIC),
            ("cat", categorical, CATEGORICAL),
        ]
    )


def make_pipeline(model, scale: bool = False) -> Pipeline:
    return Pipeline(
        [
            ("prep", make_preprocessor(scale=scale)),
            ("model", model),
        ]
    )


def metric_block(y_true, y_pred, y_score) -> dict:
    report_labels = (0, 1)
    per_class = []
    names = {0: "Погиб", 1: "Выжил"}
    for label in report_labels:
        per_class.append(
            {
                "id": label,
                "label": names[label],
                "precision": float(precision_score(y_true, y_pred, pos_label=label, zero_division=0)),
                "recall": float(recall_score(y_true, y_pred, pos_label=label, zero_division=0)),
                "f1": float(f1_score(y_true, y_pred, pos_label=label, zero_division=0)),
                "support": int((y_true == label).sum()),
            }
        )
    block = {
        "accuracy": float(accuracy_score(y_true, y_pred)),
        "precision": float(precision_score(y_true, y_pred, pos_label=1, zero_division=0)),
        "recall": float(recall_score(y_true, y_pred, pos_label=1, zero_division=0)),
        "f1": float(f1_score(y_true, y_pred, pos_label=1, zero_division=0)),
        "precision_macro": float(precision_score(y_true, y_pred, average="macro", zero_division=0)),
        "recall_macro": float(recall_score(y_true, y_pred, average="macro", zero_division=0)),
        "f1_macro": float(f1_score(y_true, y_pred, average="macro", zero_division=0)),
        "roc_auc": None if y_score is None else float(roc_auc_score(y_true, y_score)),
        "per_class": per_class,
        "confusion_matrix": confusion_matrix(y_true, y_pred, labels=[0, 1]).astype(int).tolist(),
    }
    if y_score is not None:
        fpr, tpr, _thresholds = roc_curve(y_true, y_score, pos_label=1)
        block["roc"] = {"fpr": [float(v) for v in fpr], "tpr": [float(v) for v in tpr]}
    else:
        block["roc"] = None
    return block


def evaluate_estimator(model, x_test, y_test) -> dict:
    pred = model.predict(x_test)
    score = model.predict_proba(x_test)[:, list(model.classes_).index(1)]
    if list(model.classes_) != [0, 1]:
        raise RuntimeError(f"Ожидались классы [0, 1], получены {list(model.classes_)}")
    return metric_block(y_test, pred, score)


def clean_name(feature_name: str) -> str:
    return re.sub(r"^(num|cat)__", "", feature_name)


def detail_label(feature_name: str) -> str:
    return DETAIL_LABELS.get(feature_name, feature_name)


def grouped_importance(detailed: list[dict]) -> list[dict]:
    buckets: dict[str, float] = {}
    for row in detailed:
        name = row["name"]
        group = name
        for categorical in CATEGORICAL:
            if name.startswith(categorical + "_"):
                group = categorical
                break
        buckets[group] = buckets.get(group, 0.0) + float(row["importance"])
    rows = [
        {
            "name": name,
            "label": GROUP_LABELS.get(name, name),
            "importance": value,
        }
        for name, value in buckets.items()
    ]
    rows.sort(key=lambda row: row["importance"], reverse=True)
    return rows


def impurity_tables(pipeline: Pipeline) -> tuple[list[dict], list[dict]]:
    names = [clean_name(name) for name in pipeline.named_steps["prep"].get_feature_names_out()]
    values = pipeline.named_steps["model"].feature_importances_
    detailed = [
        {
            "name": name,
            "label": detail_label(name),
            "importance": float(value),
        }
        for name, value in zip(names, values)
    ]
    detailed.sort(key=lambda row: row["importance"], reverse=True)
    return detailed, grouped_importance(detailed)


def permutation_table(pipeline, x_test, y_test, repeats: int) -> list[dict]:
    result = permutation_importance(
        pipeline,
        x_test,
        y_test,
        n_repeats=repeats,
        random_state=RANDOM_STATE,
        scoring="f1",
        n_jobs=-1,
    )
    rows = []
    for name, mean, std in zip(x_test.columns, result.importances_mean, result.importances_std):
        rows.append(
            {
                "name": str(name),
                "label": GROUP_LABELS.get(str(name), str(name)),
                "mean": float(mean),
                "std": float(std),
            }
        )
    rows.sort(key=lambda row: row["mean"], reverse=True)
    return rows


def public_params(model, keys: list[str]) -> dict:
    params = model.get_params()
    return {key: params[key] for key in keys}


def json_params(params: dict) -> dict:
    cleaned = {}
    for key, value in params.items():
        short = key.split("model__", 1)[-1]
        if isinstance(value, (np.floating, float)):
            cleaned[short] = float(value)
        elif isinstance(value, (np.integer, int)):
            cleaned[short] = int(value)
        else:
            cleaned[short] = None if value is None else value
    return cleaned


def top_search_rows(search: GridSearchCV, limit: int = 8) -> list[dict]:
    cv = search.cv_results_
    order = np.argsort(cv["mean_test_score"])[::-1][:limit]
    rows = []
    for index in order:
        rows.append(
            {
                "params": json_params(cv["params"][int(index)]),
                "mean_f1": float(cv["mean_test_score"][int(index)]),
                "std_f1": float(cv["std_test_score"][int(index)]),
            }
        )
    return rows


def fit_search(pipeline, grid, x_train, y_train, cv) -> tuple[GridSearchCV, float]:
    search = GridSearchCV(
        pipeline,
        grid,
        scoring="f1",
        cv=cv,
        n_jobs=-1,
        refit=True,
        error_score="raise",
    )
    started = time.perf_counter()
    search.fit(x_train, y_train)
    return search, time.perf_counter() - started


def learning_rate_study(x_train, y_train, cv, rates, n_estimators, max_depth) -> dict:
    scores = np.zeros((len(rates), n_estimators), dtype=float)
    started = time.perf_counter()
    for rate_index, rate in enumerate(rates):
        print(f"  кривая learning_rate={rate}", flush=True)
        for train_index, valid_index in cv.split(x_train, y_train):
            pipeline = make_pipeline(
                GradientBoostingClassifier(
                    learning_rate=rate,
                    n_estimators=n_estimators,
                    max_depth=max_depth,
                    random_state=RANDOM_STATE,
                )
            )
            pipeline.fit(x_train.iloc[train_index], y_train[train_index])
            transformed = pipeline.named_steps["prep"].transform(x_train.iloc[valid_index])
            y_valid = y_train[valid_index]
            for tree_index, prediction in enumerate(pipeline.named_steps["model"].staged_predict(transformed)):
                scores[rate_index, tree_index] += f1_score(
                    y_valid,
                    prediction,
                    pos_label=1,
                    zero_division=0,
                )
    scores /= CV_FOLDS
    peaks = []
    for rate, curve in zip(rates, scores):
        peak_at = int(np.argmax(curve))
        peaks.append(
            {
                "learning_rate": float(rate),
                "n_estimators": peak_at + 1,
                "mean_f1": float(curve[peak_at]),
                "final_f1": float(curve[-1]),
            }
        )
    return {
        "max_depth": max_depth,
        "learning_rates": [float(rate) for rate in rates],
        "n_estimators": list(range(1, n_estimators + 1)),
        "mean_f1": scores.tolist(),
        "peaks": peaks,
        "seconds": time.perf_counter() - started,
    }


def feature_dictionary(dataset: dict) -> list[dict]:
    age_pct = next(row["pct"] for row in dataset["missing"] if row["feature"] == "age")
    fare_pct = next(row["pct"] for row in dataset["missing"] if row["feature"] == "fare")
    embarked_pct = next(row["pct"] for row in dataset["missing"] if row["feature"] == "embarked")
    return [
        {
            "name": "pclass",
            "label": "Класс билета",
            "kind": "числовой",
            "imputation": "пропусков нет",
            "note": "1, 2 или 3; порядок сохранён, one-hot не нужен",
        },
        {
            "name": "age",
            "label": "Возраст",
            "kind": "числовой",
            "imputation": "медиана обучающего фолда",
            "note": f"пропуск у {pct(age_pct)} строк",
        },
        {
            "name": "fare",
            "label": "Стоимость билета",
            "kind": "числовой",
            "imputation": "медиана обучающего фолда",
            "note": f"пропуск у {pct(fare_pct)} строк; нулевых тарифов: {dataset['zero_fare']}",
        },
        {
            "name": "family_size",
            "label": "Размер семьи",
            "kind": "числовой",
            "imputation": "пропусков нет",
            "note": "sibsp + parch + 1, сам пассажир входит в размер",
        },
        {
            "name": "sex",
            "label": "Пол",
            "kind": "категориальный",
            "imputation": "пропусков нет",
            "note": "one-hot: female, male",
        },
        {
            "name": "embarked",
            "label": "Порт посадки",
            "kind": "категориальный",
            "imputation": "мода обучающего фолда",
            "note": f"C, Q, S; пропуск у {pct(embarked_pct)} строк; затем one-hot",
        },
        {
            "name": "title",
            "label": "Обращение",
            "kind": "категориальный",
            "imputation": "пропусков нет",
            "note": "из имени; редкие титулы собраны в Rare",
        },
        {
            "name": "deck",
            "label": "Палуба",
            "kind": "категориальный",
            "imputation": "отдельный уровень Missing",
            "note": "первая буква каюты; пустая каюта не заменяется модой",
        },
    ]


def dropped_columns(dataset: dict) -> list[dict]:
    boat_known = dataset["leakage"]["boat_known"]
    boat_unknown = dataset["leakage"]["boat_unknown"]
    body_known = dataset["leakage"]["body_known"]
    home_pct = next(row["pct"] for row in dataset["missing"] if row["feature"] == "home.dest")
    cabin_pct = next(row["pct"] for row in dataset["missing"] if row["feature"] == "cabin")
    return [
        {
            "name": "boat",
            "label": "Шлюпка",
            "reason": (
                f"Если шлюпка записана, выживают {pct(boat_known['survived_rate'])} "
                f"из {boat_known['count']} человек. Если записи нет — "
                f"{pct(boat_unknown['survived_rate'])} из {boat_unknown['count']}. "
                "Номер шлюпки становится известен по факту спасения, это утечка ответа."
            ),
        },
        {
            "name": "body",
            "label": "Номер тела",
            "reason": (
                f"Номер тела заполнен у {body_known['count']} пассажиров, "
                f"выживших среди них {body_known['survived']}. "
                "Признак напрямую сообщает, что человек погиб."
            ),
        },
        {
            "name": "name",
            "label": "Имя",
            "reason": "Уникальный идентификатор. Из строки оставлено только обращение.",
        },
        {
            "name": "ticket",
            "label": "Номер билета",
            "reason": "Высокая кардинальность, почти идентификатор. В модель не входит.",
        },
        {
            "name": "cabin",
            "label": "Номер каюты",
            "reason": (
                f"Сырой номер пропущен у {pct(cabin_pct)} строк и редко повторяется. "
                "Вместо него используется палуба."
            ),
        },
        {
            "name": "home.dest",
            "label": "Пункт назначения",
            "reason": (
                f"Поле пустое у {pct(home_pct)} пассажиров и содержит сотни разных строк. "
                "Для этой задачи из него не собирался отдельный признак."
            ),
        },
        {
            "name": "sibsp",
            "label": "Братья, сёстры, супруги",
            "reason": "Входит в размер семьи вместе с parch, отдельно в матрицу не ставится.",
        },
        {
            "name": "parch",
            "label": "Родители и дети",
            "reason": "Входит в размер семьи вместе с sibsp.",
        },
    ]


def scaler_experiment(x_train, y_train, x_test, y_test) -> dict:
    plain = make_pipeline(RandomForestClassifier(random_state=RANDOM_STATE), scale=False)
    scaled = make_pipeline(RandomForestClassifier(random_state=RANDOM_STATE), scale=True)
    plain.fit(x_train, y_train)
    scaled.fit(x_train, y_train)
    pred_plain = plain.predict(x_test)
    pred_scaled = scaled.predict(x_test)
    disagreements = int((pred_plain != pred_scaled).sum())
    without_f1 = float(f1_score(y_test, pred_plain, pos_label=1, zero_division=0))
    with_f1 = float(f1_score(y_test, pred_scaled, pos_label=1, zero_division=0))
    identical = disagreements == 0
    if identical:
        text = (
            "Прогнозы случайного леса со StandardScaler и без него совпали на всех объектах контрольной выборки. "
            "Дерево ставит порог по порядку значений одного признака, а линейное масштабирование этот порядок не меняет. "
            "Дальше и случайный лес, и градиентный бустинг обучаются без масштабирования."
        )
    elif abs(with_f1 - without_f1) < 0.005:
        place = ru_form(disagreements, "объекте", "объектах", "объектах")
        text = (
            f"Прогнозы разошлись на {disagreements} {place} из {len(y_test)}. "
            f"F1 без масштабирования — {num(without_f1)}, со StandardScaler — {num(with_f1)}. "
            "Сдвиг лежит в шуме численных порогов, а не в пользе нормализации. "
            "Основные модели ниже обучаются без масштабирования."
        )
    else:
        text = (
            f"F1 без масштабирования — {num(without_f1)}, со StandardScaler — {num(with_f1)}, "
            f"{disagreements} {ru_form(disagreements, 'расхождение', 'расхождения', 'расхождений')} из {len(y_test)}. "
            "Для деревьев такой разрыв не повод оставлять масштабирование: "
            "оно не добавляет новой информации о порядке значений. Основные модели идут без него."
        )
    return {
        "without_f1": without_f1,
        "with_f1": with_f1,
        "predictions_identical": identical,
        "n_disagreements": disagreements,
        "n_test": int(len(y_test)),
        "text": text,
    }


def model_record(params: dict, metrics: dict) -> dict:
    return {"params": params, "metrics": metrics}


def run_experiment(fast: bool) -> dict:
    print("Загрузка OpenML Titanic…", flush=True)
    raw = load_raw()
    frame, y, titles = prepare(raw)
    dataset = build_eda(raw, frame, y, titles)

    x_train, x_test, y_train, y_test = train_test_split(
        frame,
        y,
        test_size=TEST_SIZE,
        random_state=RANDOM_STATE,
        stratify=y,
    )
    x_train = x_train.reset_index(drop=True)
    x_test = x_test.reset_index(drop=True)
    y_train = np.asarray(y_train, dtype=int)
    y_test = np.asarray(y_test, dtype=int)
    cv = StratifiedKFold(n_splits=CV_FOLDS, shuffle=True, random_state=RANDOM_STATE)

    print("Проверка масштабирования…", flush=True)
    scaler = scaler_experiment(x_train, y_train, x_test, y_test)

    majority = int(np.bincount(y_train).argmax())
    majority_pred = np.full_like(y_test, majority)
    majority_metrics = metric_block(y_test, majority_pred, None)

    if fast:
        rf_grid = {
            "model__n_estimators": [40],
            "model__max_depth": [4, None],
            "model__min_samples_leaf": [1],
            "model__max_features": ["sqrt"],
        }
        gb_grid = {
            "model__learning_rate": [0.1],
            "model__n_estimators": [40],
            "model__max_depth": [2, 3],
        }
        lr_rates = [0.1, 0.5]
        lr_trees = 40
        perm_repeats = 5
    else:
        rf_grid = {
            "model__n_estimators": [100, 300, 500],
            "model__max_depth": [4, 8, 16, None],
            "model__min_samples_leaf": [1, 4, 10],
            "model__max_features": ["sqrt", 0.5],
        }
        gb_grid = {
            "model__learning_rate": [0.05, 0.1, 0.2],
            "model__n_estimators": [150, 300],
            "model__max_depth": [2, 3, 4],
        }
        lr_rates = [0.01, 0.05, 0.1, 0.2, 0.5]
        lr_trees = 400
        perm_repeats = 30

    rf_keys = [
        "n_estimators",
        "criterion",
        "max_depth",
        "min_samples_split",
        "min_samples_leaf",
        "max_features",
        "bootstrap",
    ]
    gb_keys = [
        "n_estimators",
        "learning_rate",
        "max_depth",
        "min_samples_leaf",
        "subsample",
        "max_features",
    ]

    print("Случайный лес, исходные параметры…", flush=True)
    rf_baseline_model = make_pipeline(RandomForestClassifier(random_state=RANDOM_STATE))
    rf_baseline_model.fit(x_train, y_train)
    rf_baseline = model_record(
        public_params(rf_baseline_model.named_steps["model"], rf_keys),
        evaluate_estimator(rf_baseline_model, x_test, y_test),
    )

    print("GridSearchCV случайного леса…", flush=True)
    rf_search, rf_seconds = fit_search(
        make_pipeline(RandomForestClassifier(random_state=RANDOM_STATE)),
        rf_grid,
        x_train,
        y_train,
        cv,
    )
    rf_tuned = model_record(
        json_params(rf_search.best_params_),
        evaluate_estimator(rf_search.best_estimator_, x_test, y_test),
    )
    print(
        f"  лучший CV F1 {rf_search.best_score_:.4f}, тест F1 {rf_tuned['metrics']['f1']:.4f}",
        flush=True,
    )
    rf_detail, rf_grouped = impurity_tables(rf_search.best_estimator_)
    rf_perm = permutation_table(rf_search.best_estimator_, x_test, y_test, perm_repeats)

    print("Градиентный бустинг, исходные параметры…", flush=True)
    gb_baseline_model = make_pipeline(GradientBoostingClassifier(random_state=RANDOM_STATE))
    gb_baseline_model.fit(x_train, y_train)
    gb_baseline = model_record(
        public_params(gb_baseline_model.named_steps["model"], gb_keys),
        evaluate_estimator(gb_baseline_model, x_test, y_test),
    )

    print("GridSearchCV градиентного бустинга…", flush=True)
    gb_search, gb_seconds = fit_search(
        make_pipeline(GradientBoostingClassifier(random_state=RANDOM_STATE)),
        gb_grid,
        x_train,
        y_train,
        cv,
    )
    gb_tuned = model_record(
        json_params(gb_search.best_params_),
        evaluate_estimator(gb_search.best_estimator_, x_test, y_test),
    )
    print(
        f"  лучший CV F1 {gb_search.best_score_:.4f}, тест F1 {gb_tuned['metrics']['f1']:.4f}",
        flush=True,
    )
    gb_detail, gb_grouped = impurity_tables(gb_search.best_estimator_)
    gb_perm = permutation_table(gb_search.best_estimator_, x_test, y_test, perm_repeats)

    print("Исследование learning_rate и числа деревьев…", flush=True)
    study = learning_rate_study(
        x_train,
        y_train,
        cv,
        rates=lr_rates,
        n_estimators=lr_trees,
        max_depth=3,
    )
    print(f"  кривые готовы за {study['seconds']:.1f} с", flush=True)

    def search_block(search: GridSearchCV, grid: dict, seconds: float) -> dict:
        best_index = int(np.argmax(search.cv_results_["mean_test_score"]))
        return {
            "param_grid": json_params(grid),
            "n_candidates": int(len(search.cv_results_["params"])),
            "cv": CV_FOLDS,
            "scoring": "f1",
            "best_params": json_params(search.best_params_),
            "best_cv_f1": float(search.best_score_),
            "best_cv_std": float(search.cv_results_["std_test_score"][best_index]),
            "top": top_search_rows(search),
            "seconds": seconds,
        }

    return {
        "meta": {
            "title": "Лабораторная работа. Случайный лес и градиентный бустинг",
            "dataset_name": "Titanic",
            "sklearn_version": sklearn_version,
            "source": "sklearn.datasets.fetch_openml('titanic', version=1, parser='liac-arff')",
            "positive_class": "выжил",
            "random_state": RANDOM_STATE,
            "test_size": TEST_SIZE,
            "cv_folds": CV_FOLDS,
            "fast": fast,
            "permutation_repeats": perm_repeats,
        },
        "dataset": dataset,
        "split": {
            "train": int(len(y_train)),
            "test": int(len(y_test)),
            "train_survived_rate": float(y_train.mean()),
            "test_survived_rate": float(y_test.mean()),
        },
        "features": feature_dictionary(dataset),
        "dropped": dropped_columns(dataset),
        "scaler_check": scaler,
        "baseline_majority": {
            "predicts": majority,
            "label": "погиб" if majority == 0 else "выжил",
            "metrics": majority_metrics,
        },
        "random_forest": {
            "baseline": rf_baseline,
            "search": search_block(rf_search, rf_grid, rf_seconds),
            "tuned": rf_tuned,
            "importance_detail": rf_detail,
            "importance_grouped": rf_grouped,
            "permutation": rf_perm,
        },
        "gradient_boosting": {
            "baseline": gb_baseline,
            "search": search_block(gb_search, gb_grid, gb_seconds),
            "tuned": gb_tuned,
            "importance_detail": gb_detail,
            "importance_grouped": gb_grouped,
            "permutation": gb_perm,
        },
        "learning_rate_study": study,
    }


def by_value(rows: list[dict]) -> dict:
    return {row["value"]: row for row in rows}


def join_labels(rows: list[dict], limit: int = 3) -> str:
    picked = rows[:limit]
    parts = [f"{row['label']} ({pct(row['importance'])})" for row in picked]
    if len(parts) == 1:
        return parts[0]
    return ", ".join(parts[:-1]) + " и " + parts[-1]


def describe_delta(before: float, after: float) -> str:
    delta = after - before
    if delta > 0.005:
        return f"вырос с {num(before)} до {num(after)}"
    if delta < -0.005:
        return f"снизился с {num(before)} до {num(after)}"
    return f"почти не изменился: {num(before)} против {num(after)}"


def format_param(key: str, value) -> str:
    names = {
        "n_estimators": "число деревьев",
        "max_depth": "глубина",
        "min_samples_leaf": "минимум объектов в листе",
        "min_samples_split": "минимум объектов для ветвления",
        "max_features": "признаков в узле",
        "learning_rate": "скорость обучения",
        "criterion": "критерий",
        "bootstrap": "bootstrap",
        "subsample": "доля подвыборки",
    }
    label = names.get(key, key)
    if value is None and key == "max_depth":
        rendered = "без ограничения"
    elif isinstance(value, bool):
        rendered = "да" if value else "нет"
    elif isinstance(value, float):
        rendered = rate_text(value)
    else:
        rendered = str(value)
    return f"{label} {rendered}"


def format_params(params: dict, keys: list[str]) -> str:
    return ", ".join(format_param(key, params[key]) for key in keys if key in params)


def build_narrative(results: dict) -> dict:
    dataset = results["dataset"]
    split = results["split"]
    died = dataset["target_counts"]["died"]
    survived = dataset["target_counts"]["survived"]
    rows = dataset["rows"]
    sex = by_value(dataset["rates"]["sex"])
    pclass = by_value(dataset["rates"]["pclass"])
    titles = by_value(dataset["rates"]["title"])
    age_bins = [row for row in dataset["rates"]["age_bins"] if row["count"] >= 30 and row["survived_rate"] is not None]
    youngest = max(age_bins, key=lambda row: row["survived_rate"])
    oldest = min(age_bins, key=lambda row: row["survived_rate"])
    deck = dataset["deck_summary"]
    leakage = dataset["leakage"]
    scaler = results["scaler_check"]
    majority = results["baseline_majority"]
    rf = results["random_forest"]
    gb = results["gradient_boosting"]
    study = results["learning_rate_study"]

    corr = dataset["fare_pclass_corr"]
    corr_text = (
        f"Номер класса и стоимость билета связаны: корреляция Пирсона r = {num(corr)}. "
        "Класс 1 — самый дорогой, поэтому знак отрицательный. "
        "Важность этих двух признаков нельзя складывать как два независимых объяснения."
        if corr < 0
        else f"Корреляция Пирсона номера класса и стоимости билета равна {num(corr)}."
    )

    master = titles.get("Master")
    mister = titles.get("Mr")
    if master and mister and master["survived_rate"] > mister["survived_rate"] + 0.15:
        title_sentence = (
            f"Обращение Master — это мальчики: выживают {pct(master['survived_rate'])} "
            f"({master['count']} человек). Взрослые мужчины с обращением Mr выживают "
            f"{pct(mister['survived_rate'])} ({mister['count']} человек). "
            "Пол сам по себе обе группы относит к мужчинам, обращение их разделяет."
        )
    else:
        title_sentence = "Обращение извлечено из имени и собрано в пять уровней: Mr, Mrs, Miss, Master и Rare."

    age_sentence = (
        f"Самая высокая выживаемость среди возрастных корзин с не менее чем 30 человеками — "
        f"«{youngest['label']}», {pct(youngest['survived_rate'])} при {youngest['count']} пассажирах. "
        f"Самая низкая — «{oldest['label']}», {pct(oldest['survived_rate'])}."
    )

    overview = (
        f"Задача — бинарная классификация. По сведениям о пассажире нужно предсказать, выжил он. "
        f"Положительный класс — «выжил». Выборка OpenML содержит {rows} пассажиров: "
        f"выжили {survived} ({pct(survived / rows)}), погибли {died} ({pct(died / rows)}). "
        "Загрузка идёт через sklearn.datasets.fetch_openml, имя titanic, версия 1."
    )

    eda = "\n\n".join(
        [
            (
                f"Женщины выживают в {pct(sex['female']['survived_rate'])} случаев "
                f"({sex['female']['count']} человек), мужчины — в {pct(sex['male']['survived_rate'])} "
                f"({sex['male']['count']} человек). "
                f"По классам билета: 1 класс — {pct(pclass[1]['survived_rate'])}, "
                f"2 класс — {pct(pclass[2]['survived_rate'])}, "
                f"3 класс — {pct(pclass[3]['survived_rate'])}."
            ),
            title_sentence,
            age_sentence,
            (
                f"Каюта известна у {deck['known_count']} пассажиров, выживаемость среди них "
                f"{pct(deck['known_survived_rate'])}. Там, где каюта пустая, выживаемость "
                f"{pct(deck['missing_survived_rate'])} при {deck['missing_count']} человеках. "
                f"Среди пассажиров с известной каютой доля первого класса — {pct(deck['known_first_class_share'])}. "
                "Буква палубы в значительной степени повторяет дороговизну билета."
            ),
            corr_text,
        ]
    )

    leakage_text = (
        f"Шлюпка записана у {leakage['boat_known']['count']} пассажиров, "
        f"из них выжили {leakage['boat_known']['survived']} ({pct(leakage['boat_known']['survived_rate'])}). "
        f"Без записи о шлюпке выжили {leakage['boat_unknown']['survived']} из {leakage['boat_unknown']['count']} "
        f"({pct(leakage['boat_unknown']['survived_rate'])}). "
        f"Номер тела заполнен у {leakage['body_known']['count']} человек и только у погибших. "
        "Оба поля отвечают на вопрос почти напрямую и в матрицу признаков не входят. "
        "Имя, номер билета и пункт назначения тоже убраны: это идентификаторы, а не обстоятельства рейса. "
        "Из имени остаётся обращение, из номера каюты — палуба."
    )

    preprocessing = "\n\n".join(
        [
            (
                f"После очистки остаётся {len(results['features'])} признаков. "
                "Возраст, стоимость и порт заполняются внутри пайплайна: медиана и мода считаются на обучающих строках фолда, "
                "контрольная выборка в этих статистиках не участвует. "
                "Пустая каюта кодируется уровнем Missing, а не модой: отсутствие записи само по себе связано с классом билета. "
                "Категории sex, embarked, title и deck переводятся one-hot-кодированием с handle_unknown='ignore'."
            ),
            scaler["text"],
            (
                f"Обучающая часть — {split['train']} пассажиров "
                f"(доля выживших {pct(split['train_survived_rate'])}), "
                f"контрольная — {split['test']} "
                f"(доля выживших {pct(split['test_survived_rate'])}). "
                "Разбиение стратифицированное, random_state = 42, доля контроля 20%."
            ),
        ]
    )

    def model_text(title: str, block: dict, param_keys: list[str]) -> str:
        metrics = block["metrics"]
        return (
            f"{title} обучен с параметрами: {format_params(block['params'], param_keys)}. "
            f"На контрольной выборке accuracy {num(metrics['accuracy'])}, "
            f"precision {num(metrics['precision'])}, recall {num(metrics['recall'])}, "
            f"F1 {num(metrics['f1'])}, macro-F1 {num(metrics['f1_macro'])}, "
            f"ROC-AUC {num(metrics['roc_auc'])}. "
            "Precision, recall и F1 здесь посчитаны для класса «выжил»."
        )

    rf_keys = ["n_estimators", "max_depth", "min_samples_leaf", "max_features"]
    gb_keys = ["n_estimators", "learning_rate", "max_depth", "min_samples_leaf"]
    rf_base_metrics = rf["baseline"]["metrics"]
    gb_base_metrics = gb["baseline"]["metrics"]
    maj = majority["metrics"]

    rf_baseline = "\n\n".join(
        [
            model_text("Случайный лес с исходными параметрами sklearn", rf["baseline"], rf_keys),
            (
                f"Константа «{majority['label']}», оцененная по моде обучающей части, "
                f"даёт на контроле accuracy {num(maj['accuracy'])} и F1 выживших {num(maj['f1'])}. "
                f"Лес поднимает F1 с {num(maj['f1'])} до {num(rf_base_metrics['f1'])}. "
                "Accuracy сама по себе здесь слабый ориентир: класс «погиб» уже занимает большую часть выборки."
            ),
        ]
    )

    def tuning_text(name: str, block: dict, param_keys: list[str]) -> str:
        base_f1 = block["baseline"]["metrics"]["f1"]
        tuned_f1 = block["tuned"]["metrics"]["f1"]
        search = block["search"]
        best = search["best_params"]
        cv_gap = tuned_f1 - search["best_cv_f1"]
        if cv_gap > 0.01:
            relation = f"Контрольный F1 выше среднего по кросс-валидации на {num(cv_gap)}"
        elif cv_gap < -0.01:
            relation = f"Контрольный F1 ниже среднего по кросс-валидации на {num(abs(cv_gap))}"
        else:
            relation = f"Контрольный F1 близок к кросс-валидации (разница {num(cv_gap)})"
        cv_note = (
            f"{relation}. Разброс лучшей конфигурации по фолдам — ±{num(search['best_cv_std'])}."
        )
        auc_before = block["baseline"]["metrics"]["roc_auc"]
        auc_after = block["tuned"]["metrics"]["roc_auc"]
        if auc_after < auc_before - 0.005:
            auc_clause = (
                f"ROC-AUC при этом {num(auc_after)} против {num(auc_before)} у исходной модели: "
                "решётка максимизировала F1, а не площадь под ROC."
            )
        elif auc_after > auc_before + 0.005:
            auc_clause = f"ROC-AUC вырос с {num(auc_before)} до {num(auc_after)}."
        else:
            auc_clause = f"ROC-AUC равен {num(auc_after)}."
        depth_note = ""
        if block["baseline"]["params"].get("max_depth") is None and best.get("max_depth") is not None:
            same_depth = sum(
                1 for row in search["top"] if row["params"].get("max_depth") == best.get("max_depth")
            )
            if same_depth >= 4:
                depth_note = (
                    f" Глубина {best['max_depth']} повторяется в {same_depth} из {len(search['top'])} "
                    "лучших строк решётки. Неограниченная глубина исходного леса на этих данных "
                    "проигрывает короткому дереву."
                )
        return "\n\n".join(
            [
                (
                    f"GridSearchCV проверил {search['n_candidates']} "
                    f"{ru_form(search['n_candidates'], 'комбинацию', 'комбинации', 'комбинаций')} "
                    f"при {search['cv']}-фолдовой кросс-валидации. Метрика подбора — F1 класса «выжил». "
                    f"Лучшая комбинация: {format_params(best, param_keys)}. "
                    f"Средний F1 на фолдах {num(search['best_cv_f1'])}."
                ),
                (
                    f"Та же конфигурация заново обучена на всей обучающей части и проверена на контроле. "
                    f"F1 {describe_delta(base_f1, tuned_f1)}. "
                    f"Accuracy стала {num(block['tuned']['metrics']['accuracy'])}, "
                    f"precision {num(block['tuned']['metrics']['precision'])}, "
                    f"recall {num(block['tuned']['metrics']['recall'])}. "
                    + auc_clause
                    + " "
                    + cv_note
                    + depth_note
                ),
            ]
        )

    def importance_text(block: dict) -> str:
        grouped = block["importance_grouped"]
        perm = block["permutation"]
        detail = block["importance_detail"]
        top_detail = ", ".join(f"{row['label']} ({pct(row['importance'])})" for row in detail[:4])
        same_leader = grouped[0]["name"] == perm[0]["name"]
        if same_leader:
            agreement = (
                "Перестановочная важность на контрольной выборке ставит на первое место тот же признак — "
                f"«{perm[0]['label']}»: перемешивание снижает F1 в среднем на {num(perm[0]['mean'])} "
                f"(стандартное отклонение {num(perm[0]['std'])})."
            )
        else:
            agreement = (
                f"Перестановочная важность на контроле ставит первым признак «{perm[0]['label']}» "
                f"(падение F1 на {num(perm[0]['mean'])} ± {num(perm[0]['std'])}), "
                f"а внутренняя важность деревьев — признак «{grouped[0]['label']}». "
                "Так бывает, когда признаки дублируют друг друга: дерево пользуется одним, "
                "а при его порче модель опирается на второй."
            )
        collinear = {row["name"] for row in grouped[:3]}
        collinear_note = ""
        if "sex" in collinear and "title" in collinear:
            collinear_note = (
                " Пол и обращение делят один и тот же сигнал: Mr и Master — мужчины, Miss и Mrs — женщины. "
                "Доли внутренней важности между ними дробить нельзя, как будто это независимые причины."
            )
        return "\n\n".join(
            [
                (
                    "Суммарная внутренняя важность собрана с one-hot-уровней обратно на исходные поля. "
                    f"Крупнее всего: {join_labels(grouped)}. "
                    f"На отдельных кодированных столбцах лидируют {top_detail}."
                ),
                agreement + collinear_note,
            ]
        )

    peaks = study["peaks"]
    best_peak = max(peaks, key=lambda row: row["mean_f1"])
    earliest = min(peaks, key=lambda row: (row["n_estimators"], -row["mean_f1"]))
    latest = max(peaks, key=lambda row: row["n_estimators"])
    degrading = [row for row in peaks if row["mean_f1"] - row["final_f1"] > 0.01]
    if degrading:
        listed = ", ".join(
            f"шаг {rate_text(row['learning_rate'])} теряет после пика {num(row['mean_f1'] - row['final_f1'])}"
            for row in degrading
        )
        degrade_sentence = (
            "На части кривых качество после пика снижается, то есть дополнительные деревья уже подгоняют композицию под фолды: "
            + listed
            + "."
        )
    else:
        degrade_sentence = (
            "Ни одна кривая к концу сетки не теряет больше 0,01 F1 относительно своего пика: "
            "на этой глубине явного переобучения по числу деревьев не видно."
        )
    learning_text = "\n\n".join(
        [
            (
                f"Скорость обучения и число деревьев разобраны отдельно от решётки, при фиксированной глубине {study['max_depth']}. "
                f"Для каждого шага обучен один бустинг до {study['n_estimators'][-1]} деревьев, "
                "а F1 после каждого добавленного дерева усреднён по тем же пяти фолдам обучающей части. "
                "Контрольная выборка в этом графике не используется."
            ),
            (
                f"Максимум среднего F1 — {num(best_peak['mean_f1'])} при скорости {rate_text(best_peak['learning_rate'])} "
                f"и {best_peak['n_estimators']} деревьях. "
                f"Раньше всех пика достигает шаг {rate_text(earliest['learning_rate'])} "
                f"({earliest['n_estimators']} деревьев, F1 {num(earliest['mean_f1'])}). "
                f"Дольше всех растёт шаг {rate_text(latest['learning_rate'])}: пик на {latest['n_estimators']} деревьях."
                + (
                    " На этой сетке больший шаг достигает пика раньше."
                    if earliest["learning_rate"] > latest["learning_rate"]
                    and earliest["n_estimators"] < latest["n_estimators"]
                    else ""
                )
            ),
            degrade_sentence,
        ]
    )

    rf_f1 = rf["tuned"]["metrics"]["f1"]
    gb_f1 = gb["tuned"]["metrics"]["f1"]
    gap = gb_f1 - rf_f1
    noise = max(rf["search"]["best_cv_std"], gb["search"]["best_cv_std"])
    shared = [
        GROUP_LABELS[name]
        for name in ("sex", "title", "pclass", "fare", "age", "deck", "family_size", "embarked")
        if name in {row["name"] for row in rf["importance_grouped"][:3]}
        and name in {row["name"] for row in gb["importance_grouped"][:3]}
    ]
    if len(shared) >= 2:
        shared_list = ", ".join(shared[:-1]) + " и " + shared[-1]
    else:
        shared_list = ", ".join(shared)
    shared_text = (
        f"В первой тройке обеих моделей есть {shared_list}."
        if shared
        else "Состав первой тройки у леса и бустинга различается."
    )
    if abs(gap) <= noise:
        winner = (
            f"На контроле F1 настроенного леса {num(rf_f1)}, настроенного бустинга {num(gb_f1)}. "
            f"Разрыв {num(abs(gap))} не больше стандартного отклонения кросс-валидации ({num(noise)}). "
            f"Контрольная выборка из {split['test']} человек не разделяет эти две модели надёжно. "
            + shared_text
        )
    elif gap > 0:
        winner = (
            f"На контроле F1 бустинга {num(gb_f1)} против {num(rf_f1)} у леса. "
            f"Разрыв {num(gap)} больше типичного разброса фолдов {num(noise)}. "
            "Это описание одного отложенного куска: по нему модели заново не отбирались. "
            + shared_text
        )
    else:
        winner = (
            f"На контроле F1 леса {num(rf_f1)} против {num(gb_f1)} у бустинга. "
            f"Разрыв {num(abs(gap))} больше типичного разброса фолдов {num(noise)}. "
            "Это описание одного отложенного куска: по нему модели заново не отбирались. "
            + shared_text
        )

    comparison = winner

    conclusions = [
        (
            f"Рабочая модель предсказывает выживание по классу билета, полу, возрасту, стоимости, размеру семьи, "
            f"порту посадки, обращению и палубе. Шлюпка и номер тела исключены: первая отделяет выживших "
            f"с долей {pct(leakage['boat_known']['survived_rate'])}, второй заполнен только у погибших."
        ),
        (
            f"Масштабирование для этих двух моделей не используется. "
            f"Проверка на случайном лесе: F1 {num(scaler['without_f1'])} без StandardScaler и "
            f"{num(scaler['with_f1'])} с ним, "
            f"{scaler['n_disagreements']} {ru_form(scaler['n_disagreements'], 'расхождение', 'расхождения', 'расхождений')} прогноза."
        ),
        (
            f"Исходный случайный лес даёт F1 {num(rf_base_metrics['f1'])} против {num(maj['f1'])} у константы «погиб». "
            f"После GridSearchCV ({rf['search']['n_candidates']} "
            f"{ru_form(rf['search']['n_candidates'], 'комбинация', 'комбинации', 'комбинаций')}) "
            f"контрольный F1 равен {num(rf_f1)} "
            f"при средней кросс-валидации {num(rf['search']['best_cv_f1'])}."
        ),
        (
            f"Исходный градиентный бустинг даёт F1 {num(gb_base_metrics['f1'])}. "
            f"Решётка из {gb['search']['n_candidates']} "
            f"{ru_form(gb['search']['n_candidates'], 'комбинации', 'комбинаций', 'комбинаций')} выбирает "
            f"{format_params(gb['search']['best_params'], gb_keys)} "
            f"и получает контрольный F1 {num(gb_f1)}."
        ),
        (
            f"При глубине {study['max_depth']} лучший средний F1 кривых скорости обучения — "
            f"{num(best_peak['mean_f1'])} (шаг {rate_text(best_peak['learning_rate'])}, "
            f"{best_peak['n_estimators']} деревьев)."
            + (
                " Больший шаг на этой сетке выходит на пик при меньшем числе деревьев."
                if earliest["learning_rate"] > latest["learning_rate"]
                and earliest["n_estimators"] < latest["n_estimators"]
                else ""
            )
        ),
        (
            f"Наибольший вклад во внутреннюю важность леса вносит {rf['importance_grouped'][0]['label'].lower()} "
            f"({pct(rf['importance_grouped'][0]['importance'])}), "
            f"у бустинга — {gb['importance_grouped'][0]['label'].lower()} "
            f"({pct(gb['importance_grouped'][0]['importance'])}). "
            "Пол, обращение и класс билета описывают пересекающиеся группы пассажиров, поэтому их доли не являются независимыми вкладами."
        ),
    ]

    return {
        "overview": overview,
        "eda": eda,
        "leakage": leakage_text,
        "preprocessing": preprocessing,
        "rf_baseline": rf_baseline,
        "rf_tuning": tuning_text("Случайный лес", rf, rf_keys),
        "rf_importance": importance_text(rf),
        "gb_baseline": model_text(
            "Градиентный бустинг с исходными параметрами sklearn",
            gb["baseline"],
            gb_keys,
        ),
        "gb_tuning": tuning_text("Градиентный бустинг", gb, gb_keys),
        "gb_importance": importance_text(gb),
        "learning_rate": learning_text,
        "comparison": comparison,
        "conclusions": conclusions,
    }


def style_plots() -> None:
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "axes.spines.top": False,
            "axes.spines.right": False,
            "figure.facecolor": "white",
            "axes.facecolor": "white",
            "axes.grid": True,
            "grid.color": "#e3dcd0",
            "grid.linewidth": 0.6,
            "axes.edgecolor": "#1d1a16",
            "axes.labelcolor": "#1d1a16",
            "xtick.color": "#1d1a16",
            "ytick.color": "#1d1a16",
            "text.color": "#1d1a16",
            "axes.titlesize": 12,
            "axes.labelsize": 10,
        }
    )


def save_figure(fig: plt.Figure, name: str) -> None:
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(FIG_DIR / name, dpi=140)
    plt.close(fig)


def plot_missing(results: dict) -> None:
    rows = [row for row in results["dataset"]["missing"] if row["missing"] > 0]
    rows = list(reversed(rows))
    fig, ax = plt.subplots(figsize=(7.2, 4.2))
    ax.barh([row["label"] for row in rows], [row["pct"] * 100 for row in rows], color="#1e4d3a")
    ax.set_xlabel("Доля пропусков, %")
    ax.set_title("Пропуски в исходной таблице Titanic")
    save_figure(fig, "missing.png")


def plot_sex_class(results: dict) -> None:
    rows = results["dataset"]["rates"]["sex_pclass"]
    classes = [1, 2, 3]
    width = 0.36
    fig, ax = plt.subplots(figsize=(6.6, 4.2))
    x = np.arange(len(classes))
    for offset, sex, color, label in (
        (-width / 2, "female", "#1e4d3a", "Женщины"),
        (width / 2, "male", "#c46b3a", "Мужчины"),
    ):
        rates = [
            next(row["survived_rate"] for row in rows if row["pclass"] == pclass and row["sex"] == sex)
            for pclass in classes
        ]
        ax.bar(x + offset, [rate * 100 for rate in rates], width=width, color=color, label=label)
    ax.set_xticks(x, ["1 класс", "2 класс", "3 класс"])
    ax.set_ylabel("Доля выживших, %")
    ax.set_ylim(0, 100)
    ax.set_title("Выживаемость по полу и классу билета")
    ax.legend(frameon=False)
    save_figure(fig, "survival_sex_class.png")


def plot_confusion(cm: list[list[int]], title: str, name: str) -> None:
    matrix = np.asarray(cm)
    fig, ax = plt.subplots(figsize=(4.6, 4.0))
    ax.imshow(matrix, cmap="Greens", vmin=0)
    ax.set_xticks([0, 1], ["Погиб", "Выжил"])
    ax.set_yticks([0, 1], ["Погиб", "Выжил"])
    ax.set_xlabel("Прогноз")
    ax.set_ylabel("Факт")
    ax.set_title(title)
    ax.grid(False)
    peak = matrix.max() if matrix.max() else 1
    for i in range(2):
        for j in range(2):
            color = "white" if matrix[i, j] > peak * 0.55 else "#1d1a16"
            ax.text(j, i, str(int(matrix[i, j])), ha="center", va="center", color=color, fontsize=14)
    save_figure(fig, name)


def plot_importance(rows: list[dict], title: str, name: str, value_key: str = "importance") -> None:
    picked = list(reversed(rows[:8]))
    fig, ax = plt.subplots(figsize=(7.2, 4.4))
    ax.barh([row["label"] for row in picked], [row[value_key] for row in picked], color="#1e4d3a")
    ax.set_xlabel("Доля суммарного снижения неоднородности" if value_key == "importance" else "Падение F1 при перемешивании")
    ax.set_title(title)
    save_figure(fig, name)


def plot_roc(results: dict) -> None:
    series = [
        ("Лес, исходные", results["random_forest"]["baseline"], "#8aa18f"),
        ("Лес после подбора", results["random_forest"]["tuned"], "#1e4d3a"),
        ("Бустинг, исходные", results["gradient_boosting"]["baseline"], "#e0b49a"),
        ("Бустинг после подбора", results["gradient_boosting"]["tuned"], "#c46b3a"),
    ]
    fig, ax = plt.subplots(figsize=(6.4, 5.4))
    ax.plot([0, 1], [0, 1], color="#b7afa4", linewidth=1)
    for label, block, color in series:
        roc = block["metrics"]["roc"]
        auc = block["metrics"]["roc_auc"]
        ax.plot(roc["fpr"], roc["tpr"], color=color, linewidth=2, label=f"{label}, AUC {auc:.3f}")
    ax.set_xlabel("Доля ложных тревог")
    ax.set_ylabel("Доля найденных выживших")
    ax.set_title("ROC на контрольной выборке")
    ax.legend(frameon=False, fontsize=8)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    save_figure(fig, "roc.png")


def plot_learning_rate(results: dict) -> None:
    study = results["learning_rate_study"]
    colors = ["#3d5a80", "#1e4d3a", "#6e5b3c", "#c46b3a", "#8c3d4a"]
    fig, ax = plt.subplots(figsize=(7.4, 4.6))
    xs = study["n_estimators"]
    for index, (rate, curve) in enumerate(zip(study["learning_rates"], study["mean_f1"])):
        ax.plot(xs, curve, color=colors[index % len(colors)], linewidth=1.8, label=f"шаг {rate}")
    ax.set_xlabel("Число деревьев")
    ax.set_ylabel("F1 на кросс-валидации")
    ax.set_title(f"Скорость обучения при глубине {study['max_depth']}")
    ax.legend(frameon=False, fontsize=8)
    save_figure(fig, "learning_rate.png")


def make_plots(results: dict) -> None:
    style_plots()
    plot_missing(results)
    plot_sex_class(results)
    plot_confusion(
        results["random_forest"]["baseline"]["metrics"]["confusion_matrix"],
        "Случайный лес, исходные параметры",
        "cm_rf_baseline.png",
    )
    plot_confusion(
        results["random_forest"]["tuned"]["metrics"]["confusion_matrix"],
        "Случайный лес после подбора",
        "cm_rf_tuned.png",
    )
    plot_confusion(
        results["gradient_boosting"]["baseline"]["metrics"]["confusion_matrix"],
        "Бустинг, исходные параметры",
        "cm_gb_baseline.png",
    )
    plot_confusion(
        results["gradient_boosting"]["tuned"]["metrics"]["confusion_matrix"],
        "Бустинг после подбора",
        "cm_gb_tuned.png",
    )
    plot_importance(
        results["random_forest"]["importance_grouped"],
        "Случайный лес: важность признаков",
        "importance_rf.png",
    )
    plot_importance(
        results["gradient_boosting"]["importance_grouped"],
        "Бустинг: важность признаков",
        "importance_gb.png",
    )
    plot_importance(
        results["random_forest"]["permutation"],
        "Случайный лес: перестановочная важность",
        "permutation_rf.png",
        value_key="mean",
    )
    plot_roc(results)
    plot_learning_rate(results)


def save_results(results: dict) -> None:
    RESULTS_PATH.parent.mkdir(parents=True, exist_ok=True)
    RESULTS_PATH.write_text(
        json.dumps(to_jsonable(results), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"Записано {RESULTS_PATH}", flush=True)


def assert_results(results: dict) -> None:
    used = {row["name"] for row in results["features"]}
    leaked = {"boat", "body", "name", "ticket", "cabin", "home.dest", "sibsp", "parch"}
    if used & leaked:
        raise RuntimeError(f"В модель попали исключённые поля: {used & leaked}")
    for family in ("random_forest", "gradient_boosting"):
        for stage in ("baseline", "tuned"):
            matrix = np.asarray(results[family][stage]["metrics"]["confusion_matrix"])
            if int(matrix.sum()) != results["split"]["test"]:
                raise RuntimeError(f"Матрица {family}/{stage} не сходится с размером контроля")
            for key in ("accuracy", "precision", "recall", "f1", "roc_auc"):
                value = results[family][stage]["metrics"][key]
                if not 0 <= value <= 1:
                    raise RuntimeError(f"Метрика {family}/{stage}/{key} вне [0, 1]: {value}")
        grouped = results[family]["importance_grouped"]
        total = sum(row["importance"] for row in grouped)
        if abs(total - 1) > 1e-6:
            raise RuntimeError(f"Важность {family} суммируется в {total}, а не в 1")
    study = results["learning_rate_study"]
    n_rates = len(study["learning_rates"])
    n_trees = len(study["n_estimators"])
    if len(study["mean_f1"]) != n_rates or any(len(row) != n_trees for row in study["mean_f1"]):
        raise RuntimeError("Размер матрицы кривых скорости обучения не совпал с осями")
    if results["meta"]["fast"]:
        return
    if results["random_forest"]["search"]["n_candidates"] < 20:
        raise RuntimeError("Полная решётка леса слишком короткая")
    if results["gradient_boosting"]["search"]["n_candidates"] < 10:
        raise RuntimeError("Полная решётка бустинга слишком короткая")


def main() -> None:
    args = parse_args()
    if args.from_results:
        results = json.loads(RESULTS_PATH.read_text(encoding="utf-8"))
        results["narrative"] = build_narrative(results)
        assert_results(results)
        save_results(results)
        make_plots(results)
        return

    results = run_experiment(fast=args.fast)
    results["narrative"] = build_narrative(results)
    assert_results(results)
    save_results(results)
    make_plots(results)
    rf = results["random_forest"]["tuned"]["metrics"]["f1"]
    gb = results["gradient_boosting"]["tuned"]["metrics"]["f1"]
    print(f"Готово. Контрольный F1: лес {rf:.4f}, бустинг {gb:.4f}", flush=True)


if __name__ == "__main__":
    main()
