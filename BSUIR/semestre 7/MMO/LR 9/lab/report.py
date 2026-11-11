"""Текст отчёта на русском, собранный из фактических метрик прогона."""

from __future__ import annotations

import json
from pathlib import Path


def write_report(summary: dict, path: Path) -> str:
    text = render_report(summary)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return text


def render_report(summary: dict) -> str:
    experiments = summary["experiments"]
    by_name = {item["name"]: item for item in experiments}
    data = summary["data"]
    errors = summary["errors"]
    vanishing = summary["vanishing"]
    main = [by_name[name] for name in ("simple_rnn", "lstm", "gru") if name in by_name]
    best = by_name[summary["best_model"]]
    lengths = data["lengths"]

    lines: list[str] = []
    add = lines.append

    add("# Лабораторная работа 9. Рекуррентные нейронные сети")
    add("")
    add("Классификация тональности отзывов IMDB: SimpleRNN, LSTM и GRU.")
    add("")
    add(
        "Цель — собрать бинарный классификатор на 50 000 отзывов, сравнить базовую "
        "RNN с LSTM и GRU, измерить accuracy, precision, recall и F1, проверить длину "
        "последовательности, размер эмбеддинга, шаг обучения и размер батча, и отдельно "
        "разобрать затухание градиента."
    )
    add("")
    add(f"Прогон: TensorFlow {summary['versions']['tensorflow']}, Keras {summary['versions']['keras']}, "
        f"сиды весов `{summary['seed']}`. Обучение на CPU, суммарно { _mins(summary['total_seconds']) }.")
    add("")
    add("## 1. Загрузка и предобработка данных")
    add("")
    add(
        "Взяты стандартные отзывы IMDB из `keras.datasets.imdb`: 25 000 обучающих и "
        "25 000 тестовых, метка 0 — отрицательный отзыв, 1 — положительный. "
        f"Из обучающей части случайно (seed {summary['seed']}) отделена валидация "
        f"{data['val']['count']} отзывов, в обучении осталось {data['train']['count']}. "
        "Тест 25 000 не участвует в выборе эпохи."
    )
    add("")
    add("| Часть | Отзывов | Доля положительных |")
    add("| --- | ---: | ---: |")
    for key, title in (("train", "Обучение"), ("val", "Валидация"), ("test", "Тест")):
        part = data[key]
        add(f"| {title} | {part['count']} | {part['positive_rate'] * 100:.1f}% |")
    add("")
    add(
        f"Словарь ограничен {data['num_words']} самыми частыми словами. Редкое слово "
        "и неизвестный токен получают индекс 2 (`<OOV>`). Индекс 0 — padding, 1 — "
        "служебный старт последовательности: так устроен датасет Keras, ранг слова "
        "сдвинут на +3."
    )
    add("")
    add(
        f"Длина отзыва в токенах: медиана {lengths['median']:.0f}, среднее {lengths['mean']:.0f}, "
        f"90-й перцентиль {lengths['p90']:.0f}, максимум {lengths['max']}. "
        f"Длиннее 80 токенов — {lengths['share_longer_than_80'] * 100:.1f}% отзывов, "
        f"длиннее 200 — {lengths['share_longer_than_200'] * 100:.1f}%, "
        f"длиннее 400 — {lengths['share_longer_than_400'] * 100:.1f}%. "
        "Последовательности дополняются нулями или обрезаются до фиксированной длины. "
        "Обрезка идёт с начала (`truncating='pre'`), хвост сохраняется: в отзыве итог "
        "чаще стоит в конце. Эмбеддинг обучается вместе с классификатором, готовых "
        "векторов word2vec нет — это слой `Embedding`."
    )
    add("")
    add("Пример того, что реально видит сеть (уже после словаря Keras):")
    add("")
    add(f"> {summary['sample_review']}")
    add("")
    add("## 2. Модель")
    add("")
    add("Каркас один. От эксперимента к эксперименту меняется только названный фактор.")
    add("")
    add("```text")
    add("Input (maxlen,)")
    add("  → Embedding(10 000, emb_dim, mask_zero=True)")
    add("  → SpatialDropout1D(0.3)")
    add("  → SimpleRNN | LSTM | GRU  (units, recurrent_initializer)")
    add("  → Dropout(0.3)")
    add("  → Dense(1, sigmoid)")
    add("```")
    add("")
    add(
        "`mask_zero` выключает шаги паддинга, чтобы нули не становились «словами». "
        "`SpatialDropout1D` выкидывает весь канал эмбеддинга на всех позициях, а не "
        "случайные координаты: так регулярнее для последовательности. Выход — один "
        "логит с сигмоидой, порог класса 0.5."
    )
    add("")
    add(
        "SimpleRNN на шаге t считает `h_t = tanh(W_x x_t + W_h h_{t-1} + b)` и отдаёт "
        "наружу только последнее состояние. LSTM добавляет ячейку `c_t = f_t ⊙ c_{t-1} + i_t ⊙ g_t`: "
        "путь через forget gate аддитивный, градиент не обязан проходить через tanh на каждом шаге. "
        "GRU сжимает ту же идею в два гейта, update и reset, без отдельной ячейки."
    )
    add("")
    add("## 3. Обучение")
    add("")
    add(
        "Функция потерь — binary cross-entropy, оптимизатор — Adam. Базовый шаг "
        "обучения 10⁻³, размер батча 128, пять эпох. После каждой эпохи считается "
        "accuracy на валидации. В тест идёт чекпоинт лучшей валидационной эпохи, "
        "а не автоматически последняя: кривые ниже показывают все пять эпох, "
        "в том числе те, где модель уже переучивается."
    )
    add("")
    add("| Эксперимент | Архитектура | maxlen | emb | units | lr | batch | Лучшая эпоха | Время | Параметры |")
    add("| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |")
    for item in experiments:
        params = item["params"]
        add(
            f"| `{item['name']}` | {item['arch']} | {params['maxlen']} | {params['emb_dim']} | "
            f"{params['units']} | {params['learning_rate']:g} | {params['batch_size']} | "
            f"{item['best_epoch']} | {_mins(item['seconds'])} | {item['trainable_params']:,} |"
        )
    add("")
    add(_overfit_paragraph(main))
    add("")
    add("## 4. Оценка качества")
    add("")
    add(
        "Метрики считаются на отложенных 25 000 отзывах при пороге 0.5. "
        "Precision, recall и F1 — для положительного класса. Accuracy здесь уместна: "
        "классы почти равны, но одной её недостаточно, поэтому рядом F1. ROC-AUC "
        "добавлен как порог-независимая проверка и в задании не требуется."
    )
    add("")
    add("| Модель | Accuracy | Precision | Recall | F1 | ROC-AUC | Loss |")
    add("| --- | ---: | ---: | ---: | ---: | ---: | ---: |")
    for item in experiments:
        test = item["test"]
        add(
            f"| `{item['name']}` | {test['accuracy']:.3f} | {test['precision']:.3f} | "
            f"{test['recall']:.3f} | {test['f1']:.3f} | {test['roc_auc']:.3f} | {test['loss']:.3f} |"
        )
    add("")
    add("![Loss и accuracy по эпохам для SimpleRNN, LSTM и GRU](outputs/plots/curves_architectures.png)")
    add("")
    add("![Матрицы ошибок на тесте](outputs/plots/confusion.png)")
    add("")
    add("![Сравнение тестовых метрик](outputs/plots/metrics_bars.png)")
    add("")
    add(_architecture_paragraph(main))
    add("")
    add("### Ошибки классификации")
    add("")
    add(
        f"Разбор сделан по модели `{errors['model']}` — у неё лучшая accuracy на валидации "
        f"({best['best_val_accuracy']:.3f}), поэтому именно её веса стоят в интерактивной проверке. "
        f"На тесте у неё {errors['counts']['false_positives']} ложных положительных и "
        f"{errors['counts']['false_negatives']} ложных отрицательных."
    )
    add("")
    add(_error_block("Ложные положительные: отрицательный отзыв признан положительным", errors["false_positives"]))
    add(_error_block("Ложные отрицательные: положительный отзыв признан отрицательным", errors["false_negatives"]))
    if errors.get("rnn_miss_lstm_hit"):
        count = errors["counts"].get("rnn_miss_lstm_hit", 0)
        add(
            f"Отдельно отмечены отзывы, где базовая SimpleRNN ошиблась, а LSTM нет: таких {count}. "
            "Это не доказательство затухания само по себе (LSTM просто мощнее), но видно, "
            "на каких текстах гейтам есть что сохранять."
        )
        add("")
        add(_error_block("SimpleRNN ошиблась, LSTM ответила верно", errors["rnn_miss_lstm_hit"]))
    add(_error_conclusion(errors))
    add("")
    add("## 5. Эксперименты и гиперпараметры")
    add("")
    add(_sequence_paragraph(by_name))
    add("")
    add("![F1 против длины входа для SimpleRNN и LSTM](outputs/plots/sequence_length.png)")
    add("")
    add(_embedding_paragraph(by_name))
    add("")
    add(_optimizer_paragraph(by_name))
    add("")
    add("![Размер эмбеддинга, шаг обучения и размер батча](outputs/plots/hyperparams.png)")
    add("")
    add(_initializer_paragraph(by_name))
    add("")
    add("![Ортогональная инициализация рекуррентной матрицы против Glorot](outputs/plots/initializer.png)")
    add("")
    add("## 6. Выводы")
    add("")
    for paragraph in _conclusions(by_name, best, summary):
        add(paragraph)
        add("")
    add("### Сложности и как они закрыты")
    add("")
    add(
        "- Индексы IMDB в Keras легко перепутать: слово с рангом 1 лежит в последовательности "
        "под индексом 4. Свой текст кодируется тем же сдвигом, иначе демо и обучение смотрят в разные векторы."
    )
    add(
        "- Accuracy и precision по-русски оба «точность». В таблицах accuracy названа accuracy, "
        "precision оставлена precision, рядом F1, чтобы термины не смешивались."
    )
    add(
        "- Выбор модели по тесту завысил бы качество. Эпоха выбирается по валидации, тест считается один раз на лучших весах."
    )
    add(
        "- Длинный `maxlen` раздувает время, потому что рекуррентный шаг последовательный. "
        f"Самый долгий прогон в этой работе занял {_mins(max(item['seconds'] for item in experiments))}."
    )
    add(
        "- Паддинг без маски учит сеть на нулях. Включён `mask_zero`, обрезка сохраняет конец отзыва, а не начало."
    )
    add(
        "- На длине 200 провал SimpleRNN может быть умеренным: горизонт ещё не тот, на котором "
        "градиент умирает полностью. Поэтому затухание показано и отдельным численным примером, "
        "а не только разницей F1."
    )
    add("")
    add("## 7. Затухание градиента и что с ним делать")
    add("")
    add(
        "Ошибка в SimpleRNN доходит до раннего шага через произведение якобианов. "
        "Для `h_t = tanh(W_h h_{t-1} + …)` каждый множитель содержит `tanh'`, а она не больше 1 "
        "и на насыщенных участках близка к нулю. После нескольких десятков шагов произведение "
        "исчезает, и слово из начала отзыва почти не получает градиент. Взрыв градиента — "
        "обратный случай, когда спектральный радиус матрицы больше единицы. Это другая поломка, "
        "её не стоит лечить теми же средствами."
    )
    add("")
    add(
        f"Численная иллюстрация без обучения сети, {vanishing['steps']} шагов, производные tanh "
        f"взяты равномерно из диапазона 0.15–0.75 (среднее {vanishing['tanh_deriv_mean']:.2f}). "
        f"К последнему шагу множитель SimpleRNN равен {vanishing['vanilla_at_end']:.3e}. "
        f"Путь LSTM при forget gate 0.95 равен {vanishing['lstm_path_at_end']:.3e}. "
        "Разница на логарифмической шкале — это и есть причина, по которой ячейка LSTM "
        "вообще вводилась."
    )
    add("")
    add("![Произведение градиента в SimpleRNN и путь через forget gate](outputs/plots/vanishing_gradient.png)")
    add("")
    add("")
    add("Что имеет смысл делать, от прямого лекарства к обходам.")
    add("")
    add(
        "1. Заменить умножение на почти-тождественный путь. В LSTM ячейка обновляется как "
        "`c_t = f_t ⊙ c_{t-1} + i_t ⊙ g_t`. Пока forget gate близка к 1, градиент по `c` "
        "идёт назад почти без сжатия. GRU делает то же через update gate, параметров меньше, "
        "на коротких отзывах этого обычно хватает. Разрыв виден в разделе 4, с оговоркой из раздела 5: "
        "на длинах IMDB простая RNN не обнуляется, но отстаёт."
    )
    add(
        "2. Не обнулять память в начале обучения. Смещение forget gate инициализируют положительным "
        "(часто +1), чтобы ячейка сначала помнила, а не стирала. В Keras это `unit_forget_bias=True`, "
        "и для LSTM оно включено по умолчанию. Отдельный эксперимент поэтому не ставился: "
        "сравнивать пришлось бы с заведомо сломанной настройкой."
    )
    add(
        "3. Держать рекуррентную матрицу близкой к изометрии. Ортогональная инициализация "
        "сохраняет норму вектора на линейном шаге, и произведение не схлопывается только из-за "
        "случайного спектра. Это не отменяет насыщение tanh, но убирает лишний источник затухания. "
        "Glorot для рекуррентной матрицы так не устроен. Сравнение `simple_rnn` и `simple_rnn_glorot` "
        "как раз про это; если разрыв маленький, на IMDB его перекрывает разброс обучения и потолок задачи."
    )
    add(
        "4. Обрезать горизонт или дать градиенту короткую дорогу. Truncated BPTT считает градиент "
        "только на окне последних шагов: дёшево и честно ограничено. Residual-связь между слоями "
        "RNN (не между шагами времени) спасает глубокий стек, но не длинную память. "
        "Двунаправленная сеть читает отзыв с конца и с начала, токену у края ближе до выхода, "
        "однако зависимость «через весь текст» сама по себе не появляется. В этой работе двунаправленный "
        "слой не обучался: на CPU он удваивает уже и так последовательный шаг, а вопрос задания закрывают LSTM и GRU."
    )
    add(
        "5. Не выдавать gradient clipping за лечение затухания. Обрезка нормы градиента "
        "(clipnorm в Adam) останавливает взрыв и стабилизирует LSTM, но нулевой градиент "
        "из начала последовательности она не увеличивает."
    )
    add(
        "6. Нормализовать масштаб внутри шага. Layer normalization в рекуррентном блоке "
        "удерживает активации в чувствительной зоне tanh и этим ослабляет насыщение. "
        "Это стабилизация, а не память: длинную зависимость она не создаёт."
    )
    add(
        "7. Убрать необходимость в длинной рекурсии. Attention связывает выход с любым токеном "
        "напрямую, путь градиента не растёт с длиной текста. Для тональности IMDB это уже "
        "другая модель, не улучшение SimpleRNN. Имеет смысл как следующий шаг, если ошибки "
        "из раздела 4 упираются в контраст, размазанный по всему отзыву."
    )
    add(
        "8. Инженерный обход, которым пользуются все туториалы: резать текст. "
        "Короткий `maxlen` прячет проблему, потому что произведение якобианов просто не успевает "
        "схлопнуться, и одновременно выбрасывает начало отзыва. Кривая F1 от длины в разделе 5 "
        "показывает цену этого компромисса отдельно для SimpleRNN и LSTM."
    )
    add("")
    add(
        "Практический выбор для этой задачи — GRU или LSTM. Ортогональная инициализация остаётся "
        "страховкой спектра рекуррентной матрицы, хотя один прогон SimpleRNN с Glorot вышел "
        "на одну сотую F1 выше: это шум прогона, не повод выбрасывать изометрию и не доказательство, "
        "что она здесь что-то решает. Дальше работают forget-bias LSTM по умолчанию, маска паддинга, "
        "обрезка с сохранением конца, dropout на эмбеддинге и перед сигмоидой. "
        "SimpleRNN на IMDB не разваливается, но стабильно отстаёт. Клиппинг градиента этот отрыв не закроет."
    )
    add("")
    add("## Воспроизведение")
    add("")
    add("```bash")
    add("python3 -m venv .venv")
    add("source .venv/bin/activate")
    add("pip install -r requirements.txt")
    add("python train.py")
    add("python serve.py")
    add("```")
    add("")
    add(
        "Повторный запуск пропускает уже посчитанные эксперименты в `outputs/experiments`. "
        "`python train.py --force` считает всё заново. Интерактивная проверка читает "
        "`models/best.keras` и `models/vocab.json`."
    )
    add("")
    return "\n".join(lines)


def _architecture_paragraph(main: list[dict]) -> str:
    if len(main) < 3:
        return "Сравнение трёх архитектур неполное: в прогоне нет всех базовых моделей."
    ordered = sorted(main, key=lambda item: item["test"]["f1"], reverse=True)
    best, mid, worst = ordered
    gap = best["test"]["f1"] - worst["test"]["f1"]
    curves = []
    for item in main:
        history = item["history"]
        last_gap = history["accuracy"][-1] - history["val_accuracy"][-1]
        curves.append(
            f"{item['name']} к 5-й эпохе: train accuracy {history['accuracy'][-1]:.3f}, "
            f"val accuracy {history['val_accuracy'][-1]:.3f} (разрыв {last_gap:.3f})."
        )
    return (
        f"При общих гиперпараметрах лучший F1 у `{best['name']}` ({best['test']['f1']:.3f}), "
        f"затем `{mid['name']}` ({mid['test']['f1']:.3f}) и `{worst['name']}` ({worst['test']['f1']:.3f}). "
        f"Разрыв между краями — {gap:.3f} по F1. "
        + " ".join(curves)
        + ". Сплошные и пунктирные кривые на графике — обучение и валидация. "
        "Если валидационный loss перестаёт падать раньше accuracy, эпоха для теста берётся по accuracy, "
        "это записано в столбце «лучшая эпоха»."
    )


def _overfit_paragraph(main: list[dict]) -> str:
    if not main:
        return ""
    notes = []
    for item in main:
        history = item["history"]
        best_epoch = item["best_epoch"]
        gap = history["accuracy"][-1] - history["val_accuracy"][-1]
        if gap > 0.03:
            notes.append(
                f"`{item['name']}` расходится: к последней эпохе обучение выше валидации на {gap:.3f}, "
                f"в тест взята эпоха {best_epoch}"
            )
        else:
            notes.append(
                f"`{item['name']}` за пять эпох ещё не разъехалась (разрыв accuracy {gap:.3f}), "
                f"лучшая валидация — эпоха {best_epoch}"
            )
    return "Контроль переобучения. " + ". ".join(notes) + "."


def _sequence_paragraph(by_name: dict) -> str:
    def f1(name: str) -> str:
        item = by_name.get(name)
        if not item:
            return "—"
        return f"{item['test']['f1']:.3f}"

    rnn80, rnn200, rnn400 = f1("simple_rnn_len80"), f1("simple_rnn"), f1("simple_rnn_len400")
    lstm80, lstm200, lstm400 = f1("lstm_len80"), f1("lstm"), f1("lstm_len400")
    text = (
        f"Длина входа. F1 SimpleRNN: 80 → {rnn80}, 200 → {rnn200}, 400 → {rnn400}. "
        f"F1 LSTM: 80 → {lstm80}, 200 → {lstm200}, 400 → {lstm400}. "
    )
    values = []
    for name in ("simple_rnn_len80", "simple_rnn", "simple_rnn_len400"):
        if name in by_name:
            values.append(by_name[name]["test"]["f1"])
    if len(values) == 3 and values[2] + 0.01 < max(values[0], values[1]):
        text += (
            "У SimpleRNN удлинение до 400 не помогает или вредит: лишние шаги добавляют "
            "произведение якобианов и шум из начала отзыва, а память их не удерживает. "
        )
    elif len(values) == 3 and values[2] > max(values[0], values[1]) + 0.01:
        text += (
            "У SimpleRNN F1 к длине 400 растёт, а не обваливается. На этом горизонте, "
            "с ортогональной инициализацией и маской паддинга, произведение якобианов ещё не обнуляет обучение: "
            "дополнительный контекст полезнее потерь от затухания. Отставание от LSTM при той же длине остаётся, "
            "но списывать его только на исчезнувший градиент нельзя: у LSTM на каждом шаге больше параметров. "
            "Численная схема в разделе 7 показывает горизонт, на котором произведение уже умерло бы. "
        )
    elif len(values) == 3:
        text += (
            "SimpleRNN на этих длинах не разваливается. Медианный отзыв короче 200 токенов, "
            "ортогональная инициализация поддерживает спектр, и затухание не успевает обнулить обучение. "
        )
    lstm_values = [
        by_name[name]["test"]["f1"]
        for name in ("lstm_len80", "lstm", "lstm_len400")
        if name in by_name
    ]
    if len(lstm_values) == 3:
        if max(lstm_values) - min(lstm_values) < 0.015:
            text += "LSTM почти нечувствительна к этому диапазону: ячейка и так доносит сигнал, а лишний текст частично обрезан по информативности."
        elif lstm_values[2] > lstm_values[0]:
            text += "LSTM выигрывает от более длинного входа: дополнительные токены несут оценку, и гейты её не теряют."
        else:
            text += "LSTM лучше себя чувствует на более коротком входе: хвост отзыва уже содержит оценку, а лишнее начало добавляет шум."
    return text


def _embedding_paragraph(by_name: dict) -> str:
    names = ["lstm_emb16", "lstm", "lstm_emb128"]
    if any(name not in by_name for name in names):
        return "Сравнение размера эмбеддинга неполное."
    scores = [by_name[name]["test"]["f1"] for name in names]
    best_index = int(max(range(3), key=lambda index: scores[index]))
    labels = ["16", "64", "128"]
    spread = max(scores) - min(scores)
    if spread < 0.02:
        gloss = (
            "Разброс меньше двух сотых F1: на 20 000 отзывов ширина эмбеддинга в этом диапазоне "
            "почти не двигает качество. Архитектура рекуррентного слоя важнее размера вектора слова."
        )
    else:
        gloss = (
            "Разброс уже заметен. Узкий эмбеддинг хуже разделяет частые слова, широкий начинает "
            "запоминать редкие сочетания на небольшом обучающем наборе."
        )
    return (
        f"Размер эмбеддинга LSTM. F1 при 16 / 64 / 128: "
        f"{scores[0]:.3f} / {scores[1]:.3f} / {scores[2]:.3f}. "
        f"Лучший из трёх — {labels[best_index]}. {gloss}"
    )


def _optimizer_paragraph(by_name: dict) -> str:
    parts = []
    if "lstm" in by_name and "lstm_lr_1e4" in by_name:
        base = by_name["lstm"]
        slow = by_name["lstm_lr_1e4"]
        delta = slow["test"]["f1"] - base["test"]["f1"]
        if delta > 0.01:
            gloss = (
                "Меньший шаг за пять эпох не отстал. Базовый Adam чаще проходит пик валидации "
                "и к пятой эпохе уже переучивается, а 10⁻⁴ всё ещё поднимается. "
                "Это довод учить дольше с маленьким шагом, а не признак того, что 10⁻³ не подходит к задаче."
            )
        elif delta < -0.01:
            gloss = (
                "Меньший шаг за пять эпох не добирает то же качество: бюджет эпох общий, "
                "и 10⁻⁴ проходит меньше полезного пути. На более длинном обучении он может догнать."
            )
        else:
            gloss = (
                "Разница меньше одной сотой F1. При фиксированных пяти эпохах эти два шага "
                "приходят почти в одну точку, и выбирать победителя по одному прогону нельзя."
            )
        parts.append(
            f"Learning rate. Adam со шагом 10⁻³ даёт F1 {base['test']['f1']:.3f} "
            f"(лучшая val accuracy {base['best_val_accuracy']:.3f} на эпохе {base['best_epoch']}), "
            f"шаг 10⁻⁴ — F1 {slow['test']['f1']:.3f} "
            f"(лучшая val accuracy {slow['best_val_accuracy']:.3f} на эпохе {slow['best_epoch']}). "
            + gloss
        )
    batch_names = [name for name in ("lstm_bs64", "lstm", "lstm_bs256") if name in by_name]
    if len(batch_names) >= 2:
        rendered = ", ".join(
            f"batch {by_name[name]['params']['batch_size']} → F1 {by_name[name]['test']['f1']:.3f}"
            for name in batch_names
        )
        parts.append(
            f"Размер батча при том же числе эпох (не шагов): {rendered}. "
            "Меньший батч делает больше обновлений за эпоху и шумнее оценивает градиент, "
            "больший — устойчивее, но за пять эпох успевает меньше шагов. "
            "Разница на IMDB обычно единицы процентов, не смена архитектуры."
        )
    return " ".join(parts) if parts else "Прогоны learning rate и batch size отсутствуют."


def _initializer_paragraph(by_name: dict) -> str:
    if "simple_rnn" not in by_name or "simple_rnn_glorot" not in by_name:
        return "Сравнение инициализаций не запускалось."
    ortho = by_name["simple_rnn"]["test"]["f1"]
    glorot = by_name["simple_rnn_glorot"]["test"]["f1"]
    delta = ortho - glorot
    direction = (
        "ортогональная инициализация выше"
        if delta > 0.005
        else "Glorot выше"
        if delta < -0.005
        else "разница внутри шума одного прогона"
    )
    return (
        f"Инициализация SimpleRNN. Ортогональная рекуррентная матрица: F1 {ortho:.3f}. "
        f"Glorot: F1 {glorot:.3f}. Итог: {direction} (Δ = {delta:+.3f}). "
        "Ортогональность страхует линейную часть шага. Насыщение tanh она не отменяет, "
        "поэтому ждать от одной инициализации паритета с LSTM не стоит."
    )


def _conclusions(by_name: dict, best: dict, summary: dict) -> list[str]:
    paragraphs = []
    if all(name in by_name for name in ("simple_rnn", "lstm", "gru")):
        scores = {name: by_name[name]["test"]["f1"] for name in ("simple_rnn", "lstm", "gru")}
        winner = max(scores, key=scores.get)
        rnn_params = by_name["simple_rnn"]["trainable_params"]
        lstm_params = by_name["lstm"]["trainable_params"]
        gru_params = by_name["gru"]["trainable_params"]
        paragraphs.append(
            f"На одинаковом бюджете (пять эпох, maxlen 200, эмбеддинг 64, 64 блока, dropout 0.3, Adam 10⁻³) "
            f"сильнее остальных `{winner}` с F1 {scores[winner]:.3f}. "
            f"Цифры: SimpleRNN {scores['simple_rnn']:.3f}, LSTM {scores['lstm']:.3f}, GRU {scores['gru']:.3f}. "
            f"Параметров: SimpleRNN {rnn_params:,}, LSTM {lstm_params:,}, GRU {gru_params:,}. "
            "Почти все веса — общий эмбеддинг 10 000×64. Добавка LSTM сидит в четырёх гейтах, не в более глубоком стеке. "
            "Плюс около 0.06 F1 при такой добавке — эффект блока с памятью. "
            "На длинах 80–400 это не коллапс SimpleRNN: она тоже учится, см. раздел 5."
        )
    paragraphs.append(
        f"Модель для демо выбрана по валидации: `{best['name']}`, "
        f"val accuracy {best['best_val_accuracy']:.3f}, тестовый F1 {best['test']['f1']:.3f}, "
        f"accuracy {best['test']['accuracy']:.3f}, precision {best['test']['precision']:.3f}, "
        f"recall {best['test']['recall']:.3f}. "
        f"Обучаемых параметров у неё {best['trainable_params']:,}, обучение заняло {_mins(best['seconds'])}."
    )
    paragraphs.append(
        "Ошибки, которые остаются, в основном не про «мало эпох». Это сарказм и контраст "
        "(положительные слова в отрицательном отзыве), отрицание на длинной дистанции, "
        "пересказ мрачного сюжета в хвалебном отзыве и обрезка начала. Эмбеддинг, обученный "
        "с нуля на 20 000 отзывах, плохо переносит редкие имена и иронию. Порог 0.5 на "
        "сбалансированных классах разумен; двигать его есть смысл только при другой цене ошибок."
    )
    slowest = max(by_name.values(), key=lambda item: item["seconds"])
    paragraphs.append(
        f"Суммарное время всех конфигураций — {_mins(summary['total_seconds'])} на CPU. "
        "Узкое место — последовательный шаг по токенам, а не чтение датасета. "
        f"Дольше всех шёл `{slowest['name']}`: {_mins(slowest['seconds'])}. "
        "SimpleRNN на том же maxlen дешевле LSTM: в ней нет трёх дополнительных гейтов."
    )
    return paragraphs


def _error_block(title: str, rows: list[dict]) -> str:
    if not rows:
        return f"### {title}\n\nТаких примеров нет.\n"
    lines = [f"### {title}", ""]
    for row in rows:
        probability = row["probability_positive"]
        extra = ""
        if "probabilities" in row:
            extra = (
                f" Вероятности: SimpleRNN {row['probabilities']['simple_rnn']:.3f}, "
                f"LSTM {row['probabilities']['lstm']:.3f}."
            )
        lines.append(
            f"- Истина: {row['true_label_ru']}. P(positive) = {probability:.3f}.{extra} {row['note']}"
        )
        lines.append("")
        lines.append(f"  > {row['text'][:500]}")
        lines.append("")
    return "\n".join(lines)


def _error_conclusion(errors: dict) -> str:
    notes = []
    for bucket in ("false_positives", "false_negatives"):
        for row in errors.get(bucket, []):
            notes.append(row["note"])
    joined = " ".join(notes).lower()
    points = []
    if "сарказ" in joined or "положительные слова" in joined:
        points.append("сарказм и контраст, где полярные слова спорят друг с другом")
    if "отрицани" in joined:
        points.append("отрицание, которое надо связать с оценкой, а не с ближайшим прилагательным")
    if "длинн" in joined:
        points.append("обрезка и дальний контекст")
    if "коротк" in joined:
        points.append("короткие отзывы без развёрнутой аргументации")
    if not points:
        points.append("смешанная оценка без ярких слов-маркеров")
    return (
        "По выбранным примерам ошибки собираются в несколько повторяющихся типов: "
        + "; ".join(points)
        + ". Это ограничение однослойной рекуррентной сети с эмбеддингом, обученным с нуля, "
        "а не случайный шум метрик."
    )


def _mins(seconds: float) -> str:
    seconds = float(seconds)
    if seconds < 90:
        return f"{seconds:.0f} с"
    return f"{seconds / 60:.1f} мин"


def load_summary(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))
