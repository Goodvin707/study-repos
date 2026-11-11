import results from "@/data/results.json";

import {
  BarList,
  ClassSexChart,
  formatMetric,
  LineChart,
  metricTone,
  SERIES_COLORS,
} from "@/components/charts";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Separator } from "@/components/ui/separator";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { fmt, paramLabel, paramsLine, pct, signedDelta } from "@/lib/format";

type Metrics = typeof results.random_forest.baseline.metrics;
type Stage = { metrics: Metrics };
type SearchRow = { params: object; mean_f1: number; std_f1: number };

const NAV = [
  ["Задание", "#task"],
  ["Данные", "#data"],
  ["Подготовка", "#prep"],
  ["Лес", "#forest"],
  ["Подбор леса", "#forest-tune"],
  ["Важность", "#importance"],
  ["Бустинг", "#boosting"],
  ["Скорость", "#learning-rate"],
  ["Выводы", "#conclusions"],
] as const;

const METRIC_ROWS = [
  ["Accuracy", "accuracy"],
  ["Precision", "precision"],
  ["Recall", "recall"],
  ["F1", "f1"],
  ["Macro-F1", "f1_macro"],
  ["ROC-AUC", "roc_auc"],
] as const;

function Prose({ text }: { text: string }) {
  return (
    <>
      {text.split(/\n\n+/).map((paragraph) => (
        <p key={paragraph}>{paragraph}</p>
      ))}
    </>
  );
}

function Section({
  id,
  kicker,
  title,
  children,
}: {
  id: string;
  kicker: string;
  title: string;
  children: React.ReactNode;
}) {
  return (
    <section id={id} className="scroll-mt-20 space-y-5">
      <div>
        <p className="text-xs font-semibold tracking-[0.16em] text-copper uppercase">
          {kicker}
        </p>
        <h2 className="mt-2 font-serif text-3xl tracking-tight md:text-4xl">{title}</h2>
      </div>
      <div className="space-y-4 text-[1.05rem] leading-relaxed">{children}</div>
    </section>
  );
}

function ConfusionFigure({
  title,
  matrix,
}: {
  title: string;
  matrix: Metrics["confusion_matrix"];
}) {
  const headers = ["Погиб", "Выжил"];
  const max = Math.max(...matrix.flat(), 1);
  return (
    <figure className="space-y-3">
      <h3 className="font-serif text-xl">{title}</h3>
      <table className="border-collapse text-sm">
        <thead>
          <tr>
            <th />
            <th
              colSpan={2}
              className="pb-1 text-center text-xs tracking-[0.14em] text-muted uppercase"
            >
              Прогноз
            </th>
          </tr>
          <tr>
            <th className="pr-3 pb-2 text-left text-xs tracking-[0.14em] text-muted uppercase">
              Факт
            </th>
            {headers.map((header) => (
              <th key={header} className="px-2 pb-2 text-center font-medium">
                {header}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {matrix.map((row, rowIndex) => (
            <tr key={headers[rowIndex]}>
              <th className="pr-3 text-left font-medium">{headers[rowIndex]}</th>
              {row.map((value, columnIndex) => {
                const share = value / max;
                return (
                  <td key={`${rowIndex}-${columnIndex}`} className="p-1">
                    <div
                      className="flex h-16 w-24 items-center justify-center font-serif text-2xl tabular-nums"
                      style={{
                        backgroundColor: `rgba(30, 77, 58, ${0.12 + share * 0.88})`,
                        color: share > 0.55 ? "#fbf8f2" : "#1d1a16",
                      }}
                    >
                      {value}
                    </div>
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </figure>
  );
}

function MetricStrip({ metrics }: { metrics: Metrics }) {
  return (
    <dl className="grid grid-cols-2 gap-px overflow-hidden rounded-lg border border-line bg-line sm:grid-cols-3 lg:grid-cols-6">
      {METRIC_ROWS.map(([label, key]) => (
        <div key={key} className="bg-card px-3 py-3">
          <dt className="text-xs text-muted">{label}</dt>
          <dd className="mt-1 font-serif text-2xl tabular-nums">
            {formatMetric(metrics[key])}
          </dd>
        </div>
      ))}
    </dl>
  );
}

function CompareTable({ baseline, tuned }: { baseline: Stage; tuned: Stage }) {
  return (
    <Table>
      <TableHeader>
        <TableRow>
          <TableHead>Метрика</TableHead>
          <TableHead className="text-right">Исходные параметры</TableHead>
          <TableHead className="text-right">После подбора</TableHead>
          <TableHead className="text-right">Сдвиг</TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        {METRIC_ROWS.map(([label, key]) => {
          const before = baseline.metrics[key];
          const after = tuned.metrics[key];
          return (
            <TableRow key={key}>
              <TableCell>{label}</TableCell>
              <TableCell className="text-right tabular-nums">{formatMetric(before)}</TableCell>
              <TableCell className="text-right tabular-nums">{formatMetric(after)}</TableCell>
              <TableCell className={`text-right tabular-nums ${before == null || after == null ? "text-muted" : metricTone(after, before)}`}>
                {before == null || after == null ? "—" : signedDelta(after, before)}
              </TableCell>
            </TableRow>
          );
        })}
      </TableBody>
    </Table>
  );
}

function ClassTable({ stage, title }: { stage: Stage; title: string }) {
  return (
    <div className="space-y-2">
      <h3 className="font-serif text-xl">{title}</h3>
      <Table>
        <TableHeader>
          <TableRow>
            <TableHead>Класс</TableHead>
            <TableHead className="text-right">Precision</TableHead>
            <TableHead className="text-right">Recall</TableHead>
            <TableHead className="text-right">F1</TableHead>
            <TableHead className="text-right">Объектов</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {stage.metrics.per_class.map((row) => (
            <TableRow key={row.id}>
              <TableCell>{row.label}</TableCell>
              <TableCell className="text-right tabular-nums">{fmt(row.precision)}</TableCell>
              <TableCell className="text-right tabular-nums">{fmt(row.recall)}</TableCell>
              <TableCell className="text-right tabular-nums">{fmt(row.f1)}</TableCell>
              <TableCell className="text-right tabular-nums">{row.support}</TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </div>
  );
}

function SearchTable({ rows }: { rows: readonly SearchRow[] }) {
  return (
    <Table>
      <TableHeader>
        <TableRow>
          <TableHead>Место</TableHead>
          <TableHead>Параметры</TableHead>
          <TableHead className="text-right">F1, среднее</TableHead>
          <TableHead className="text-right">СКО</TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        {rows.map((row, index) => (
          <TableRow key={paramsLine(row.params)}>
            <TableCell className="tabular-nums">{index + 1}</TableCell>
            <TableCell>{paramsLine(row.params)}</TableCell>
            <TableCell className="text-right tabular-nums">{fmt(row.mean_f1)}</TableCell>
            <TableCell className="text-right tabular-nums">{fmt(row.std_f1)}</TableCell>
          </TableRow>
        ))}
      </TableBody>
    </Table>
  );
}

function RateTable({
  caption,
  rows,
}: {
  caption: string;
  rows: { label: string; count: number; survived_rate: number | null }[];
}) {
  return (
    <Table>
      <TableHeader>
        <TableRow>
          <TableHead>{caption}</TableHead>
          <TableHead className="text-right">Пассажиры</TableHead>
          <TableHead className="text-right">Выжили</TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        {rows.map((row) => (
          <TableRow key={row.label}>
            <TableCell>{row.label}</TableCell>
            <TableCell className="text-right tabular-nums">{row.count}</TableCell>
            <TableCell className="text-right tabular-nums">
              {row.survived_rate == null ? "—" : pct(row.survived_rate)}
            </TableCell>
          </TableRow>
        ))}
      </TableBody>
    </Table>
  );
}

function gridText(value: unknown): string {
  const items = Array.isArray(value) ? value : [value];
  return items
    .map((item) =>
      item == null
        ? "без ограничения"
        : typeof item === "number"
          ? item.toLocaleString("ru-RU", { maximumFractionDigits: 3 })
          : String(item),
    )
    .join(", ");
}

function rocSeries(name: string, color: string, stage: Stage) {
  const roc = stage.metrics.roc;
  return {
    name: `${name}, AUC ${formatMetric(stage.metrics.roc_auc)}`,
    color,
    values: roc.fpr.map((fpr, index) => ({ x: fpr, y: roc.tpr[index] })),
  };
}

export function Report() {
  const narrative = results.narrative;
  const missing = results.dataset.missing.filter((row) => row.missing > 0);
  const study = results.learning_rate_study;
  const rateSeries = study.learning_rates.map((rate, index) => ({
    name: `шаг ${rate.toLocaleString("ru-RU", { maximumFractionDigits: 3 })}`,
    color: SERIES_COLORS[index % SERIES_COLORS.length],
    values: study.n_estimators.map((trees, treeIndex) => ({
      x: trees,
      y: study.mean_f1[index][treeIndex],
    })),
  }));
  const peaks = study.peaks.map((peak, index) => ({
    x: peak.n_estimators,
    y: peak.mean_f1,
    color: SERIES_COLORS[index % SERIES_COLORS.length],
  }));

  return (
    <div className="min-h-screen">
      <header className="border-b border-line">
        <div className="mx-auto max-w-5xl px-5 py-10 md:py-14">
          <p className="text-xs font-semibold tracking-[0.18em] text-muted uppercase">
            Машинное обучение · ансамбли
          </p>
          <h1 className="mt-3 max-w-3xl font-serif text-4xl leading-tight tracking-tight md:text-6xl">
            Случайный лес и градиентный бустинг
          </h1>
          <p className="mt-5 max-w-2xl text-lg leading-relaxed text-muted">
            Лабораторная на пассажирах «Титаника» из scikit-learn. Чётный вариант методички — лес,
            нечётный — бустинг. Оба посчитаны на одном отложенном куске, без утечки ответа.
          </p>
          <div className="mt-6 flex flex-wrap gap-2">
            <Badge variant="forest">OpenML Titanic · {results.dataset.rows} пассажиров</Badge>
            <Badge>sklearn {results.meta.sklearn_version}</Badge>
            <Badge>random_state {results.meta.random_state}</Badge>
            <Badge variant="copper">положительный класс — выжил</Badge>
          </div>
          <div className="mt-6">
            <Button asChild>
              <a href="#conclusions">К выводам</a>
            </Button>
          </div>
        </div>
      </header>
      <nav className="sticky top-0 z-20 border-b border-line bg-paper/95 backdrop-blur">
        <div className="mx-auto flex max-w-5xl gap-1 overflow-x-auto px-3 py-2">
          {NAV.map(([label, href]) => (
            <a
              key={href}
              href={href}
              className="shrink-0 rounded-full px-3 py-1.5 text-sm text-muted hover:bg-card hover:text-ink"
            >
              {label}
            </a>
          ))}
        </div>
      </nav>
      <main className="mx-auto max-w-5xl space-y-16 px-5 py-10 md:py-14">
        {results.meta.fast ? (
          <p className="rounded-lg border border-copper bg-copper-soft px-4 py-3 text-sm">
            Это короткий прогон для проверки контура. Итоговые цифры появляются после полного запуска analysis/lab.py.
          </p>
        ) : null}

        <Section id="task" kicker="Задание" title="Два варианта, один протокол">
          <p>
            В методичке два задания. Чётный вариант просит случайный лес: от очистки данных до графика
            важности признаков. Нечётный просит градиентный бустинг и отдельно — как скорость обучения
            и число деревьев двигают качество. В пункте 2 нечётного варианта опечатка: там написано
            «создать модель случайного леса». Ниже в этом разделе обучается бустинг.
          </p>
          <div className="grid gap-4 md:grid-cols-2">
            <Card>
              <CardHeader>
                <CardTitle>Чётный вариант. Лес</CardTitle>
              </CardHeader>
              <CardContent className="text-sm leading-relaxed">
                <ol className="list-decimal space-y-1 pl-4">
                  <li><a className="underline decoration-line underline-offset-4" href="#prep">Подготовка данных</a></li>
                  <li><a className="underline decoration-line underline-offset-4" href="#forest">Обучение с исходными параметрами</a></li>
                  <li><a className="underline decoration-line underline-offset-4" href="#forest">Accuracy, precision, recall, F1</a></li>
                  <li><a className="underline decoration-line underline-offset-4" href="#forest">Матрица ошибок</a></li>
                  <li><a className="underline decoration-line underline-offset-4" href="#forest-tune">Подбор глубины, числа деревьев и ширины узла</a></li>
                  <li><a className="underline decoration-line underline-offset-4" href="#forest-tune">GridSearchCV</a></li>
                  <li><a className="underline decoration-line underline-offset-4" href="#forest-tune">Повторная оценка</a></li>
                  <li><a className="underline decoration-line underline-offset-4" href="#importance">Важность признаков</a></li>
                  <li><a className="underline decoration-line underline-offset-4" href="#importance">График вклада</a></li>
                </ol>
              </CardContent>
            </Card>
            <Card>
              <CardHeader>
                <CardTitle>Нечётный вариант. Бустинг</CardTitle>
              </CardHeader>
              <CardContent className="text-sm leading-relaxed">
                <ol className="list-decimal space-y-1 pl-4">
                  <li><a className="underline decoration-line underline-offset-4" href="#prep">Та же подготовка</a></li>
                  <li><a className="underline decoration-line underline-offset-4" href="#boosting">Обучение с исходными параметрами</a></li>
                  <li><a className="underline decoration-line underline-offset-4" href="#boosting">Те же метрики классификации</a></li>
                  <li><a className="underline decoration-line underline-offset-4" href="#boosting">Матрица ошибок</a></li>
                  <li><a className="underline decoration-line underline-offset-4" href="#boosting-tune">Подбор скорости, числа деревьев и глубины</a></li>
                  <li><a className="underline decoration-line underline-offset-4" href="#boosting-tune">GridSearchCV</a></li>
                  <li><a className="underline decoration-line underline-offset-4" href="#boosting-tune">Повторная оценка</a></li>
                  <li><a className="underline decoration-line underline-offset-4" href="#learning-rate">Скорость обучения и число деревьев</a></li>
                </ol>
              </CardContent>
            </Card>
          </div>
          <Card>
            <CardHeader>
              <CardTitle>Протокол, чтобы контроль не участвовал в выборе</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3 text-[1.02rem] leading-relaxed">
              <p>
                Разбиение 80/20 стратифицировано по факту выживания, random_state = {results.meta.random_state}.
                Обучение — {results.split.train} пассажиров, контроль — {results.split.test}. Доля выживших
                в обеих частях {pct(results.split.test_survived_rate)}.
              </p>
              <p>
                Медиана, мода и one-hot живут внутри пайплайна. На кросс-валидации каждая статистика
                считается только по обучающим строкам своего фолда. Метрика решётки — F1 класса «выжил»:
                константа «погиб» уже набирает accuracy {fmt(results.baseline_majority.metrics.accuracy)} и
                нулевой F1.
              </p>
              <p>
                Контроль используется дважды для каждой модели: отчёт об исходных параметрах и отчёт о
                конфигурации, победившей на {results.meta.cv_folds} фолдах. По контрольным меткам гиперпараметры
                не перебираются. Кривые скорости обучения тоже считаются только по фолдам обучающей части.
              </p>
            </CardContent>
          </Card>
        </Section>

        <Section id="data" kicker="Пункт 1" title="Что в выборке и чего в ней нет">
          <Prose text={narrative.overview} />
          <Prose text={narrative.eda} />
          <BarList
            title="Пропуски в исходных столбцах"
            caption="Доля пустых ячеек по всей выгрузке OpenML. Столбцы без пропусков в график не входят: класс, имя, пол, число родственников, билет и целевая метка заполнены полностью."
            rows={missing.map((row) => ({
              label: row.label,
              value: row.pct,
              note: `${row.missing} строк`,
            }))}
            formatValue={(value) => pct(value)}
          />
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Столбец</TableHead>
                <TableHead className="text-right">Пропусков</TableHead>
                <TableHead className="text-right">Доля</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {results.dataset.missing.map((row) => (
                <TableRow key={row.feature}>
                  <TableCell>{row.label}</TableCell>
                  <TableCell className="text-right tabular-nums">{row.missing}</TableCell>
                  <TableCell className="text-right tabular-nums">{pct(row.pct)}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
          <h3 className="font-serif text-xl">Поля, которые отвечают на вопрос сами</h3>
          <Prose text={narrative.leakage} />
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Срез</TableHead>
                <TableHead className="text-right">Пассажиры</TableHead>
                <TableHead className="text-right">Выжили</TableHead>
                <TableHead className="text-right">Доля</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {(
                [
                  ["Шлюпка записана", results.dataset.leakage.boat_known],
                  ["Шлюпки нет", results.dataset.leakage.boat_unknown],
                  ["Номер тела есть", results.dataset.leakage.body_known],
                  ["Номера тела нет", results.dataset.leakage.body_unknown],
                ] as const
              ).map(([label, row]) => (
                <TableRow key={label}>
                  <TableCell>{label}</TableCell>
                  <TableCell className="text-right tabular-nums">{row.count}</TableCell>
                  <TableCell className="text-right tabular-nums">{row.survived}</TableCell>
                  <TableCell className="text-right tabular-nums">{pct(row.survived_rate)}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
          <ClassSexChart rows={results.dataset.rates.sex_pclass} />
          <RateTable caption="Пол и класс" rows={results.dataset.rates.sex_pclass} />
          <div className="grid gap-6 md:grid-cols-2">
            <RateTable caption="Обращение" rows={results.dataset.rates.title} />
            <RateTable caption="Возраст" rows={results.dataset.rates.age_bins} />
          </div>
          <div className="grid gap-6 md:grid-cols-2">
            <RateTable caption="Палуба" rows={results.dataset.rates.deck} />
            <RateTable caption="Порт посадки" rows={results.dataset.rates.embarked} />
          </div>
          <details className="rounded-lg border border-line bg-card px-4 py-3">
            <summary className="cursor-pointer font-medium">
              Как свёрнуты обращения, {results.dataset.title_map.length} исходных форм
            </summary>
            <div className="mt-3">
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>В имени</TableHead>
                    <TableHead>В модели</TableHead>
                    <TableHead className="text-right">Пассажиры</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {results.dataset.title_map.map((row) => (
                    <TableRow key={row.raw}>
                      <TableCell>{row.raw}</TableCell>
                      <TableCell>{row.mapped}</TableCell>
                      <TableCell className="text-right tabular-nums">{row.count}</TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </div>
          </details>
        </Section>

        <Section id="prep" kicker="Пункт 1" title="Очистка, кодирование, проверка масштаба">
          <Prose text={narrative.preprocessing} />
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Признак</TableHead>
                <TableHead>Тип</TableHead>
                <TableHead>Пропуски</TableHead>
                <TableHead>Как устроен</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {results.features.map((feature) => (
                <TableRow key={feature.name}>
                  <TableCell>{feature.label}</TableCell>
                  <TableCell>{feature.kind}</TableCell>
                  <TableCell>{feature.imputation}</TableCell>
                  <TableCell>{feature.note}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
          <div className="space-y-4">
            {results.dropped.map((column) => (
              <div key={column.name}>
                <p className="font-medium">{column.label}</p>
                <p className="text-muted">{column.reason}</p>
              </div>
            ))}
          </div>
        </Section>

        <Section id="forest" kicker="Чётный вариант · пункты 2–4" title="Случайный лес с исходными параметрами">
          <Prose text={narrative.rf_baseline} />
          <MetricStrip metrics={results.random_forest.baseline.metrics} />
          <p className="text-sm text-muted">
            Precision, recall и F1 в полосе — для класса «выжил». Macro-F1 усредняет оба класса без весов.
            Строки матрицы — факт, столбцы — прогноз.
          </p>
          <div className="grid gap-8 md:grid-cols-2">
            <ConfusionFigure
              title="Исходные параметры"
              matrix={results.random_forest.baseline.metrics.confusion_matrix}
            />
            <ClassTable stage={results.random_forest.baseline} title="По классам" />
          </div>
        </Section>

        <Section id="forest-tune" kicker="Чётный вариант · пункты 5–7" title="GridSearchCV для леса">
          <Prose text={narrative.rf_tuning} />
          <Card>
            <CardHeader>
              <CardTitle>Что перебиралось</CardTitle>
            </CardHeader>
            <CardContent>
              <dl className="grid gap-4 sm:grid-cols-2">
                {Object.entries(results.random_forest.search.param_grid).map(([key, value]) => (
                  <div key={key}>
                    <dt className="text-xs text-muted">{paramLabel(key)}</dt>
                    <dd className="mt-1">{gridText(value)}</dd>
                  </div>
                ))}
              </dl>
            </CardContent>
          </Card>
          <SearchTable rows={results.random_forest.search.top} />
          <CompareTable baseline={results.random_forest.baseline} tuned={results.random_forest.tuned} />
          <div className="grid gap-8 md:grid-cols-2">
            <ConfusionFigure
              title="После подбора"
              matrix={results.random_forest.tuned.metrics.confusion_matrix}
            />
            <ClassTable stage={results.random_forest.tuned} title="По классам, после подбора" />
          </div>
        </Section>

        <Section id="importance" kicker="Чётный вариант · пункты 8–9" title="Какие признаки решают задачу">
          <Prose text={narrative.rf_importance} />
          <div className="grid gap-10 lg:grid-cols-2">
            <BarList
              title="Случайный лес: внутренняя важность"
              caption="Доля суммарного снижения неоднородности Джини. One-hot-уровни сложены обратно в исходное поле, поэтому пол не распадается на «женский» и «мужской»."
              rows={results.random_forest.importance_grouped.map((row) => ({
                label: row.label,
                value: row.importance,
              }))}
              formatValue={(value) => pct(value)}
            />
            <BarList
              title="Случайный лес: перестановка на контроле"
              caption={`Среднее падение F1 класса «выжил», ${results.meta.permutation_repeats} перемешиваний столбца. Это другая шкала, не доля: единицами измеряется сам F1.`}
              rows={results.random_forest.permutation.map((row) => ({
                label: row.label,
                value: row.mean,
                note: `± ${fmt(row.std)}`,
              }))}
              formatValue={(value) => fmt(value)}
              color="#3d5a80"
            />
          </div>
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Кодированный столбец</TableHead>
                <TableHead className="text-right">Доля важности</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {results.random_forest.importance_detail.slice(0, 10).map((row) => (
                <TableRow key={row.name}>
                  <TableCell>{row.label}</TableCell>
                  <TableCell className="text-right tabular-nums">{pct(row.importance)}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </Section>

        <Section id="boosting" kicker="Нечётный вариант · пункты 2–4" title="Градиентный бустинг с исходными параметрами">
          <p>
            Модель — sklearn.ensemble.GradientBoostingClassifier. Исходные параметры библиотеки
            перечислены в тексте ниже; это не лес, несмотря на опечатку в формулировке пункта 2.
          </p>
          <Prose text={narrative.gb_baseline} />
          <MetricStrip metrics={results.gradient_boosting.baseline.metrics} />
          <div className="grid gap-8 md:grid-cols-2">
            <ConfusionFigure
              title="Исходные параметры"
              matrix={results.gradient_boosting.baseline.metrics.confusion_matrix}
            />
            <ClassTable stage={results.gradient_boosting.baseline} title="По классам" />
          </div>
        </Section>

        <Section id="boosting-tune" kicker="Нечётный вариант · пункты 5–7" title="Подбор бустинга и вклад признаков">
          <Prose text={narrative.gb_tuning} />
          <Card>
            <CardHeader>
              <CardTitle>Что перебиралось</CardTitle>
            </CardHeader>
            <CardContent>
              <dl className="grid gap-4 sm:grid-cols-3">
                {Object.entries(results.gradient_boosting.search.param_grid).map(([key, value]) => (
                  <div key={key}>
                    <dt className="text-xs text-muted">{paramLabel(key)}</dt>
                    <dd className="mt-1">{gridText(value)}</dd>
                  </div>
                ))}
              </dl>
            </CardContent>
          </Card>
          <SearchTable rows={results.gradient_boosting.search.top} />
          <CompareTable
            baseline={results.gradient_boosting.baseline}
            tuned={results.gradient_boosting.tuned}
          />
          <div className="grid gap-8 md:grid-cols-2">
            <ConfusionFigure
              title="После подбора"
              matrix={results.gradient_boosting.tuned.metrics.confusion_matrix}
            />
            <ClassTable stage={results.gradient_boosting.tuned} title="По классам, после подбора" />
          </div>
          <Prose text={narrative.gb_importance} />
          <div className="grid gap-10 lg:grid-cols-2">
            <BarList
              title="Бустинг: внутренняя важность"
              caption="Доля суммарного снижения неоднородности в деревьях композиции, уровни one-hot сложены по исходному полю."
              rows={results.gradient_boosting.importance_grouped.map((row) => ({
                label: row.label,
                value: row.importance,
              }))}
              formatValue={(value) => pct(value)}
              color="#8a4630"
            />
            <BarList
              title="Бустинг: перестановка на контроле"
              caption="Падение F1 при перемешивании столбца на контрольной выборке. Отрицательное значение значит, что столбец этой метрике не помогает."
              rows={results.gradient_boosting.permutation.map((row) => ({
                label: row.label,
                value: row.mean,
                note: `± ${fmt(row.std)}`,
              }))}
              formatValue={(value) => fmt(value)}
              color="#8a4630"
            />
          </div>
        </Section>

        <Section id="learning-rate" kicker="Нечётный вариант · пункт 8" title="Скорость обучения и число деревьев">
          <Prose text={narrative.learning_rate} />
          <LineChart
            title="F1 кросс-валидации против числа деревьев"
            caption={`Глубина зафиксирована на ${study.max_depth}. Каждая точка — среднее F1 класса «выжил» по ${results.meta.cv_folds} фолдам обучающей части. Кружки отмечают пик. При шаге 0,01 и 0,05 первые деревья ещё не отделяют класс «выжил», поэтому F1 начинается с нуля. Контрольная выборка здесь не используется. Источник: OpenML Titanic, sklearn GradientBoostingClassifier.`}
            xLabel="Число деревьев"
            yLabel="F1 на кросс-валидации"
            series={rateSeries}
            markers={peaks}
          />
          <LineChart
            title="То же семейство кривых, начиная с 40-го дерева"
            caption="Окно отрезает нулевой старт малого шага, чтобы были видны пик и последующий спад. Шаг 0,5 достигает максимума раньше, на 6 деревьях, поэтому на этом окне остаётся только его снижение. Числа пиков — в таблице."
            xLabel="Число деревьев"
            yLabel="F1 на кросс-валидации"
            series={rateSeries.map((series) => ({
              ...series,
              values: series.values.filter((point) => point.x >= 40),
            }))}
            markers={peaks.filter((peak) => peak.x >= 40)}
          />
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Скорость</TableHead>
                <TableHead className="text-right">Деревьев в пике</TableHead>
                <TableHead className="text-right">F1 в пике</TableHead>
                <TableHead className="text-right">F1 на {study.n_estimators.at(-1)} деревьях</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {study.peaks.map((peak) => (
                <TableRow key={peak.learning_rate}>
                  <TableCell className="tabular-nums">
                    {peak.learning_rate.toLocaleString("ru-RU", { maximumFractionDigits: 3 })}
                  </TableCell>
                  <TableCell className="text-right tabular-nums">{peak.n_estimators}</TableCell>
                  <TableCell className="text-right tabular-nums">{fmt(peak.mean_f1)}</TableCell>
                  <TableCell className="text-right tabular-nums">{fmt(peak.final_f1)}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </Section>

        <Section id="roc" kicker="Сравнение" title="ROC на одном и том же контроле">
          <Prose text={narrative.comparison} />
          <LineChart
            title="Доля найденных выживших против ложных тревог"
            caption={`Контрольная выборка, ${results.split.test} пассажиров, одно разбиение random_state = ${results.meta.random_state}. Пунктир — бесполезное ранжирование.`}
            xLabel="Доля ложных тревог"
            yLabel="Доля найденных выживших"
            xDomain={[0, 1]}
            yDomain={[0, 1]}
            diagonal
            series={[
              rocSeries("Лес, исходные", "#8aa18f", results.random_forest.baseline),
              rocSeries("Лес после подбора", "#1e4d3a", results.random_forest.tuned),
              rocSeries("Бустинг, исходные", "#e0b49a", results.gradient_boosting.baseline),
              rocSeries("Бустинг после подбора", "#8a4630", results.gradient_boosting.tuned),
            ]}
          />
        </Section>

        <Section id="conclusions" kicker="Итог" title="Что следует из расчёта">
          <ol className="list-decimal space-y-3 pl-5">
            {narrative.conclusions.map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ol>
          <Separator />
          <p className="text-sm leading-relaxed text-muted">
            Расчёт повторяется командой <code className="text-ink">python analysis/lab.py</code>.
            Данные забирает sklearn.datasets.fetch_openml, набор titanic версии 1.
            Рисунки скрипта лежат в analysis/figures, числа страницы — в data/results.json.
          </p>
        </Section>
      </main>
    </div>
  );
}
