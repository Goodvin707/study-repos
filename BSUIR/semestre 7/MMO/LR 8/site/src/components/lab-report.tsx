import type { ReactNode } from "react";

import { hasFigure, type ModelReport, type Narrative, type Part1, type Part2 } from "@/lib/load-lab";

function pct(value: number) {
  return `${(value * 100).toFixed(1)}%`;
}

function num(value: number, digits = 4) {
  return value.toFixed(digits);
}

function Figure({
  name,
  caption,
}: {
  name: string;
  caption: string;
}) {
  if (!hasFigure(name)) return null;
  return (
    <figure className="border border-line bg-card">
      {/* Локальные рисунки из каталога artifacts, размер заранее не известен. */}
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img src={`/lab/${name}`} alt={caption} className="w-full h-auto bg-white" />
      <figcaption className="px-3 py-2 text-sm text-muted border-t border-line">{caption}</figcaption>
    </figure>
  );
}

function Section({
  index,
  title,
  children,
}: {
  index: string;
  title: string;
  children: ReactNode;
}) {
  return (
    <section className="mt-14">
      <p className="text-rust text-sm tracking-[0.18em] uppercase">{index}</p>
      <h2 className="mt-1 text-3xl leading-tight">{title}</h2>
      <div className="mt-4 space-y-4 text-[1.05rem] leading-relaxed">{children}</div>
    </section>
  );
}

function ModelTable({ models }: { models: ModelReport[] }) {
  return (
    <div className="overflow-x-auto border border-line">
      <table className="w-full text-sm">
        <thead className="bg-[#ebe4d6] text-left">
          <tr>
            <th className="px-3 py-2 font-semibold">Модель</th>
            <th className="px-3 py-2 font-semibold">Параметры</th>
            <th className="px-3 py-2 font-semibold">Batch</th>
            <th className="px-3 py-2 font-semibold">Аугментация</th>
            <th className="px-3 py-2 font-semibold">Расписание</th>
            <th className="px-3 py-2 font-semibold">Лучшая эпоха</th>
            <th className="px-3 py-2 font-semibold">Val</th>
            <th className="px-3 py-2 font-semibold">Тест</th>
          </tr>
        </thead>
        <tbody>
          {models.map((model) => (
            <tr key={model.name} className="border-t border-line">
              <td className="px-3 py-2 font-medium">{model.title}</td>
              <td className="px-3 py-2 tabular-nums">{model.parameters.toLocaleString("ru-RU")}</td>
              <td className="px-3 py-2 tabular-nums">{model.batch_size}</td>
              <td className="px-3 py-2">{model.augment ? "да" : "нет"}</td>
              <td className="px-3 py-2">{model.cosine ? "cosine → 1e-5" : "постоянный 1e-3"}</td>
              <td className="px-3 py-2 tabular-nums">{model.best_epoch}</td>
              <td className="px-3 py-2 tabular-nums">{pct(model.best_val_acc)}</td>
              <td className="px-3 py-2 tabular-nums font-semibold">{pct(model.test_acc)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function RecallList({ model }: { model: ModelReport }) {
  const rows = Object.entries(model.recall_per_class).sort((a, b) => a[1] - b[1]);
  return (
    <div>
      <h3 className="text-xl mb-3">{model.title}</h3>
      <ul className="space-y-1.5">
        {rows.map(([label, recall]) => (
          <li key={label} className="grid grid-cols-[7.5rem_1fr_3rem] gap-2 items-center text-sm">
            <span>{label}</span>
            <span className="h-2 bg-[#e7e0d4]">
              <span
                className="block h-full"
                style={{
                  width: `${Math.max(0, Math.min(100, recall * 100))}%`,
                  background: recall < 0.6 ? "#9a3412" : "#3f6212",
                }}
              />
            </span>
            <span className="tabular-nums text-right">{pct(recall)}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

function Conclusions({ narrative }: { narrative: Narrative | null }) {
  if (!narrative) {
    return (
      <p className="text-muted">
        Числовой разбор появится здесь, когда обучение запишет файл выводов. Формулы и постановка
        задачи уже ниже по странице.
      </p>
    );
  }
  return (
    <div className="space-y-4">
      <p>{narrative.lead}</p>
      <ul className="list-disc pl-5 space-y-2">
        {narrative.what_helped.map((item) => (
          <li key={item}>{item}</li>
        ))}
      </ul>
      <h3 className="text-xl pt-2">С чем пришлось столкнуться</h3>
      <ul className="list-disc pl-5 space-y-2">
        {narrative.problems.map((item) => (
          <li key={item}>{item}</li>
        ))}
      </ul>
    </div>
  );
}

export function LabReport({
  part1,
  part2,
  narrative,
}: {
  part1: Part1 | null;
  part2: Part2 | null;
  narrative: Narrative | null;
}) {
  const ready = Boolean(part1 && part2);
  return (
    <main className="mx-auto max-w-5xl px-4 py-10 sm:px-6 sm:py-14">
      <p className="text-sm tracking-[0.22em] uppercase text-rust">Лабораторная работа · часть 1 и 2</p>
      <h1 className="mt-3 text-4xl sm:text-5xl leading-[1.05]">
        Свёрточная сеть на CIFAR-10
      </h1>
      <p className="mt-4 max-w-3xl text-lg text-muted leading-relaxed">
        60&nbsp;000 цветных изображений 32×32, десять классов. Ниже — подготовка данных, четыре
        конфигурации сети, тест, матрицы ошибок, фильтры первого слоя и сравнение своих реализаций
        AdamW и AMSGrad с Adam на 50 итерациях.
      </p>
      {!ready && (
        <p className="mt-6 border border-rust/40 bg-[#f8efe8] px-4 py-3 text-sm">
          Обучение ещё идёт или только скачивается CIFAR-10. Страница сама подхватит рисунки и
          цифры после обновления: они пишутся в каталог результатов по ходу расчёта.
        </p>
      )}

      <Section index="01" title="Данные">
        <p>
          CIFAR-10 делится на 50&nbsp;000 обучающих и 10&nbsp;000 тестовых картинок. Из обучающей
          части отдельно отложены 5&nbsp;000 изображений на валидацию (seed 42), чтобы тестовый
          набор не участвовал в выборе эпохи. Пиксели переведены из 0…255 в диапазон [0,&nbsp;1]
          делением на 255. Метки классов переведены в one-hot длины 10. Функция потерь —
          categorical cross-entropy: log-softmax по 10 логитам и минус скалярное произведение с
          one-hot. Это та же пара «softmax на выходе + categorical cross-entropy», только без
          отдельного exp, который легко переполняется.
        </p>
        <p>
          Классы: самолёт, автомобиль, птица, кошка, олень, собака, лягушка, лошадь, корабль,
          грузовик.
        </p>
        {part1 && (
          <p className="text-sm text-muted">
            Нормировка {part1.normalization}, метки {part1.labels}, оптимизатор части 1 —{" "}
            {part1.optimizer}, эпох — {part1.epochs}, валидация {part1.val_size.toLocaleString("ru-RU")}{" "}
            изображений.
          </p>
        )}
      </Section>

      <Section index="02" title="Четыре конфигурации">
        <p>
          Базовая сеть: три свёртки 3×3 (32, 64 и 128 каналов), ReLU, MaxPool 2×2 после каждой,
          затем Dropout 0.3, полносвязный слой на 256 нейронов и выход на 10 логитов. После трёх
          пулингов карта 32×32 сжимается до 4×4.
        </p>
        <p>
          Вторая сеть добавляет то, что просит задание, но оставляет рецепт обучения прежним:
          лишняя свёртка в первых двух блоках, BatchNorm, bias у свёрток выключен (сдвиг берёт на
          себя BatchNorm), Dropout сильнее — 0.15, 0.25, 0.35 по картам признаков и 0.5 перед
          выходом. Так видно, что даёт архитектура сама по себе.
        </p>
        <p>
          Третья конфигурация оставляет эту архитектуру и меняет только данные: то же lr и тот же
          batch 128, плюс отражение и crop. Четвёртая складывает аугментацию с косинусным
          снижением lr до 1e-5 и батчем 64. Так видно, что делает каждый рычаг по отдельности и
          что происходит, если повернуть их все сразу.
        </p>
        {part1 && (
          <ul className="space-y-3">
            {part1.models.map((model) => (
              <li key={model.name} className="border border-line bg-card px-4 py-3">
                <p className="font-semibold">{model.title}</p>
                <p className="mt-1 text-sm text-muted">{model.notes}</p>
              </li>
            ))}
          </ul>
        )}
      </Section>

      <Section index="03" title="Обучение">
        <p>
          Все три модели учатся 20 эпох оптимизатором Adam. На графиках — потеря и точность на
          обучении и на валидации. Чекпоинт для теста выбирается по лучшей валидационной точности,
          а не по тесту.
        </p>
        <div className="grid gap-4 md:grid-cols-2">
          <Figure name="baseline_curves.png" caption="Базовая CNN: потеря и точность." />
          <Figure name="architecture_curves.png" caption="BN и дополнительная глубина, без аугментации." />
          <Figure name="augmented_curves.png" caption="Та же архитектура плюс аугментация, lr постоянный." />
          <Figure name="improved_curves.png" caption="Аугментация, cosine и batch 64 вместе." />
          <Figure name="comparison_curves.png" caption="Валидация всех моделей на одном графике." />
        </div>
      </Section>

      <Section index="04" title="Тест и матрицы ошибок">
        {part1 ? (
          <>
            <ModelTable models={part1.models} />
            <Figure name="comparison_test.png" caption="Точность на отложенных 10 000 изображениях." />
            <div className="grid gap-4">
              <Figure name="baseline_confusion.png" caption="Матрица ошибок базовой модели. Строка — истина, столбец — прогноз." />
              <Figure name="architecture_confusion.png" caption="Матрица ошибок модели с BatchNorm и дополнительной глубиной." />
              <Figure name="augmented_confusion.png" caption="Матрица ошибок модели с аугментацией и постоянным lr." />
              <Figure name="improved_confusion.png" caption="Матрица ошибок модели, где аугментация смешана с cosine и batch 64." />
            </div>
            <div className="grid gap-8 md:grid-cols-2">
              {part1.models.map((model) => (
                <RecallList key={model.name} model={model} />
              ))}
            </div>
            <div className="grid gap-4 md:grid-cols-2">
              {part1.models.map((model) => (
                <div key={model.name}>
                  <h3 className="text-xl mb-2">{model.title}: с чем путается</h3>
                  <ol className="text-sm space-y-1 list-decimal pl-4">
                    {model.top_confusions.slice(0, 5).map((pair) => (
                      <li key={`${model.name}-${pair.true}-${pair.pred}`}>
                        {pair.true} → {pair.pred}{" "}
                        <span className="tabular-nums text-muted">({pair.count})</span>
                      </li>
                    ))}
                  </ol>
                </div>
              ))}
            </div>
          </>
        ) : (
          <p className="text-muted">Тестовые цифры появятся после последней эпохи.</p>
        )}
        <div className="grid gap-4 md:grid-cols-2">
          <Figure name="baseline_recall.png" caption="Полнота базовой модели по классам." />
          <Figure name="architecture_recall.png" caption="Полнота модели с BN." />
          <Figure name="augmented_recall.png" caption="Полнота модели с аугментацией." />
          <Figure name="improved_recall.png" caption="Полнота полной модели." />
        </div>
      </Section>

      <Section index="05" title="Примеры и фильтры">
        <p>
          Зелёная подпись — верный класс, красная — ошибка. Фильтры первого слоя показаны как
          цветные 3×3: у базовой сети это единственное место, где ядро видит исходные RGB-каналы.
          Рядом — те же ядра до обучения, чтобы было видно, что рисунок не был заложен инициализацией.
        </p>
        <div className="grid gap-4">
          <Figure name="baseline_examples.png" caption="Базовая модель: верные ответы и ошибки вперемешку." />
          <Figure name="baseline_mistakes.png" caption="Базовая модель: только ошибки." />
          <Figure name="architecture_examples.png" caption="Модель «BN и глубина»: примеры предсказаний." />
          <Figure name="augmented_examples.png" caption="Модель с аугментацией: примеры предсказаний." />
          <Figure name="improved_examples.png" caption="Полная модель: верные ответы и ошибки." />
          <Figure name="improved_mistakes.png" caption="Полная модель: только ошибки." />
        </div>
        <div className="grid gap-4 md:grid-cols-2">
          <Figure name="baseline_filters_init.png" caption="Первый слой базовой сети до обучения." />
          <Figure name="baseline_filters.png" caption="Первый слой базовой сети после обучения." />
          <Figure name="improved_filters_init.png" caption="Первый слой полной модели до обучения." />
          <Figure name="improved_filters.png" caption="Первый слой полной модели после обучения." />
        </div>
      </Section>

      <Section index="06" title="Что изменило качество">
        <Conclusions narrative={narrative} />
      </Section>

      <Section index="07" title="Если бы это был не CIFAR-10">
        {narrative ? (
          <div className="space-y-4">
            <div>
              <h3 className="text-xl">MNIST</h3>
              <p className="mt-2">{narrative.mnist}</p>
            </div>
            <div>
              <h3 className="text-xl">CIFAR-100</h3>
              <p className="mt-2">{narrative.cifar100}</p>
            </div>
            <div>
              <h3 className="text-xl">ImageNet</h3>
              <p className="mt-2">{narrative.imagenet}</p>
            </div>
          </div>
        ) : (
          <p className="text-muted">Разбор MNIST, CIFAR-100 и ImageNet будет добавлен вместе с выводами.</p>
        )}
      </Section>

      <Section index="08" title="AdamW и AMSGrad против Adam">
        <p>
          Реализованы два оптимизатора из списка задания — AdamW и AMSGrad — плюс эталонный Adam
          теми же формулами, что в PyTorch 2.15. Совпадение с <span className="font-mono text-[0.92em]">torch.optim</span>{" "}
          проверено отдельным тестом на случайных градиентах.
        </p>
        <p>
          Adam складывает weight decay в градиент, поэтому λθ попадает и в первый, и во второй
          момент. AdamW вычитает lr·λ·θ отдельно и моменты считает по чистому градиенту. AMSGrad
          хранит максимум второго момента и не даёт знаменателю сжаться после того, как градиент
          стал маленьким.
        </p>
        {narrative && (
          <ul className="list-disc pl-5 space-y-2">
            {narrative.optimizers.map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
        )}
        <div className="grid gap-4">
          <Figure
            name="opt_trajectories.png"
            caption="50 шагов на квадратичной функции. Звезда — минимум, квадрат — конец траектории."
          />
          <Figure name="opt_weight_coords.png" caption="Как по отдельности менялись веса w0 и w1." />
          <Figure name="opt_quadratic_loss.png" caption="Значение квадратичной потери, без штрафа weight decay." />
          <Figure
            name="opt_amsgrad_spike.png"
            caption="Один большой градиент. У Adam второй момент забывается, у AMSGrad остаётся максимум."
          />
          <Figure name="opt_cnn_loss.png" caption="50 шагов базовой CNN на одном и том же батче CIFAR-10." />
          <Figure name="opt_cnn_weights.png" caption="Один скалярный вес первого слоя и расстояние всех параметров от старта." />
        </div>
        {part2 && (
          <div className="overflow-x-auto border border-line">
            <table className="w-full text-sm">
              <thead className="bg-[#ebe4d6] text-left">
                <tr>
                  <th className="px-3 py-2">Оптимизатор</th>
                  <th className="px-3 py-2">Шаг</th>
                  <th className="px-3 py-2">w0</th>
                  <th className="px-3 py-2">w1</th>
                </tr>
              </thead>
              <tbody>
                {part2.quadratic.weights.map((row) => (
                  <tr key={`${row.optimizer}-${row.iteration}`} className="border-t border-line">
                    <td className="px-3 py-2">{row.optimizer}</td>
                    <td className="px-3 py-2 tabular-nums">{row.iteration}</td>
                    <td className="px-3 py-2 tabular-nums">{num(row.w0, 3)}</td>
                    <td className="px-3 py-2 tabular-nums">{num(row.w1, 3)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {part2 && (
          <p className="text-sm text-muted">
            Квадратичный опыт: lr={part2.quadratic.lr}, β={part2.quadratic.betas.join(" / ")}, λ=
            {part2.quadratic.weight_decay}, минимум в ({part2.quadratic.target.map((v) => v.toFixed(1)).join(", ")}
            ), диагональ гессиана {part2.quadratic.hessian_diag.join(" и ")}. Наблюдаемый вес сети:{" "}
            <span className="font-mono">{part2.cnn.watched_weight}</span>, старт{" "}
            {num(part2.cnn.initial_watched, 5)}.
          </p>
        )}
      </Section>

      <footer className="mt-16 border-t border-line pt-4 text-sm text-muted">
        Код обучения — модуль lab, отчёт собирается из сохранённых метрик. Повторный запуск:{" "}
        <span className="font-mono">python -m lab.part1</span> и{" "}
        <span className="font-mono">python -m lab.part2</span>.
      </footer>
    </main>
  );
}
