# Лабораторная работа 9. Рекуррентные нейронные сети

Бинарная классификация тональности отзывов IMDB (50 000 текстов) моделями SimpleRNN, LSTM и GRU на Keras.

Отчёт с метриками, графиками и разбором ошибок: [REPORT.md](REPORT.md). Та же работа открывается в браузере: графики, таблицы и поле, куда можно вставить свой английский отзыв.

## Что сравнивается

Общий каркас: `Embedding` → `SpatialDropout1D` → рекуррентный слой → `Dropout` → `Dense(1, sigmoid)`. Функция потерь `binary_crossentropy`, оптимизатор Adam, пять эпох. Эпоха для теста выбирается по accuracy на валидации.

- архитектуры SimpleRNN, LSTM и GRU при одинаковых гиперпараметрах;
- длина входа 80, 200 и 400 у SimpleRNN и LSTM;
- размер эмбеддинга 16, 64 и 128;
- learning rate `1e-3` и `1e-4`;
- размер батча 64, 128 и 256;
- ортогональная инициализация рекуррентной матрицы против Glorot у SimpleRNN.

Отдельно, без обучения сети, считается произведение градиента по времени: так виден затухающий путь SimpleRNN и путь LSTM через forget gate.

## Запуск обучения

Нужен Python 3.12.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python train.py
```

Первый запуск скачивает IMDB. Готовый эксперимент в `outputs/experiments/` не переучивается. Полный пересчёт: `python train.py --force`. Один эксперимент: `python train.py --only lstm`.

После прогона появляются `REPORT.md`, `outputs/plots/` и `models/best.keras`.

## Классификатор и страница

Два процесса.

```bash
source .venv/bin/activate
python serve.py
```

API слушает порт 43124. Во втором терминале:

```bash
cd web
npm install
npm run dev -- --hostname 0.0.0.0 --port 43123
```

Страница: http://127.0.0.1:43123

Отзыв для проверки пишется по-английски: словарь тот же, что у Keras IMDB, 10 000 самых частых слов.
