"use client";

import { useEffect, useState } from "react";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Classifier } from "@/components/classifier";
import { REPORT_NAV, ReportView } from "@/components/report-view";
import type { Experiment, Summary } from "@/lib/types";

const ARCH_LABEL: Record<string, string> = {
  rnn: "SimpleRNN",
  lstm: "LSTM",
  gru: "GRU",
};

export function LabApp() {
  const [summary, setSummary] = useState<Summary | null>(null);
  const [report, setReport] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    let timer = 0;

    async function load() {
      try {
        const [summaryResponse, reportResponse] = await Promise.all([
          fetch("/lab/summary.json", { cache: "no-store" }),
          fetch("/lab/REPORT.md", { cache: "no-store" }),
        ]);
        if (!summaryResponse.ok || !reportResponse.ok) {
          throw new Error("pending");
        }
        const nextSummary = (await summaryResponse.json()) as Summary;
        const nextReport = await reportResponse.text();
        if (!cancelled) {
          setSummary(nextSummary);
          setReport(nextReport);
        }
      } catch {
        if (!cancelled) {
          timer = window.setTimeout(load, 4000);
        }
      }
    }

    void load();
    return () => {
      cancelled = true;
      window.clearTimeout(timer);
    };
  }, []);

  if (!summary || !report) {
    return (
      <main className="mx-auto flex min-h-screen max-w-3xl flex-col justify-center px-6 py-16">
        <p className="text-sm tracking-[0.18em] text-muted-foreground uppercase">Лабораторная работа 9</p>
        <h1 className="font-heading mt-3 text-4xl tracking-tight">Рекуррентные сети ещё считаются</h1>
        <p className="mt-4 leading-7 text-muted-foreground">
          На полном IMDB обучаются SimpleRNN, LSTM и GRU, затем варианты длины, эмбеддинга,
          шага обучения и размера батча. Страница подхватит метрики, графики и разбор ошибок сама.
        </p>
      </main>
    );
  }

  const byName = Object.fromEntries(summary.experiments.map((item) => [item.name, item]));
  const best = byName[summary.best_model];
  const mainModels = ["simple_rnn", "lstm", "gru"]
    .map((name) => byName[name])
    .filter((item): item is Experiment => Boolean(item));

  return (
    <div className="min-h-screen">
      <header className="border-b border-border/80 bg-background/90 backdrop-blur">
        <div className="mx-auto flex max-w-6xl flex-col gap-6 px-5 py-8 md:px-8">
          <div className="flex flex-wrap items-center gap-2">
            <Badge variant="secondary">Лабораторная работа 9</Badge>
            <Badge variant="outline">IMDB · 50 000 отзывов</Badge>
            <Badge variant="outline">
              TF {summary.versions.tensorflow} · Keras {summary.versions.keras}
            </Badge>
          </div>
          <div className="max-w-3xl">
            <h1 className="font-heading text-4xl tracking-tight text-balance md:text-5xl">
              Рекуррентные нейронные сети
            </h1>
            <p className="mt-4 text-lg leading-8 text-muted-foreground">
              Бинарная тональность отзывов: один каркас, три рекуррентных слоя и проверка того,
              помогает ли память LSTM там, где простая RNN теряет градиент.
            </p>
          </div>
          <dl className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <Stat label="Модель для проверки" value={summary.best_model} detail={`эпоха ${best?.best_epoch ?? "—"} по валидации`} />
            <Stat label="F1 на тесте" value={best ? best.test.f1.toFixed(3) : "—"} detail={best ? `accuracy ${best.test.accuracy.toFixed(3)}` : ""} />
            <Stat label="Precision / Recall" value={best ? `${best.test.precision.toFixed(3)} / ${best.test.recall.toFixed(3)}` : "—"} detail="положительный класс" />
            <Stat label="Время всех прогонов" value={formatDuration(summary.total_seconds)} detail={`${summary.experiments.length} конфигураций на CPU`} />
          </dl>
        </div>
        <nav className="mx-auto flex max-w-6xl gap-2 overflow-x-auto px-5 pb-4 md:px-8">
          <a href="#proverka" className="shrink-0 rounded-full bg-primary px-3 py-1.5 text-sm text-primary-foreground">
            Проверка отзыва
          </a>
          {REPORT_NAV.map(([label, id]) => (
            <a
              key={id}
              href={`#${id}`}
              className="shrink-0 rounded-full bg-muted px-3 py-1.5 text-sm text-foreground/80 hover:text-foreground"
            >
              {label.replace(/^\d+\.\s*/, "")}
            </a>
          ))}
        </nav>
      </header>

      <main className="mx-auto grid max-w-6xl gap-10 px-5 py-10 md:px-8 lg:grid-cols-[minmax(0,1fr)_320px]">
        <div className="min-w-0">
          <section className="grid gap-3 md:grid-cols-3">
            {mainModels.map((item) => (
              <Card key={item.name} size="sm">
                <CardHeader>
                  <CardDescription>{ARCH_LABEL[item.arch] ?? item.arch}</CardDescription>
                  <CardTitle className="font-heading text-3xl tabular-nums">{item.test.f1.toFixed(3)}</CardTitle>
                </CardHeader>
                <CardContent className="text-sm leading-6 text-muted-foreground">
                  F1 на тесте. Accuracy {item.test.accuracy.toFixed(3)}, precision {item.test.precision.toFixed(3)},
                  recall {item.test.recall.toFixed(3)}. Валидация лучше всего на эпохе {item.best_epoch}.
                </CardContent>
              </Card>
            ))}
          </section>

          <div className="mt-10 lg:hidden">
            <Classifier model={summary.best_model} />
          </div>

          <ReportView markdown={report} />
        </div>

        <aside className="hidden lg:block">
          <div className="sticky top-6">
            <Classifier model={summary.best_model} />
            <p className="mt-4 text-sm leading-6 text-muted-foreground">
              Медиана длины отзыва — {summary.data.lengths.median.toFixed(0)} токенов, длиннее 200 —
              {" "}{(summary.data.lengths.share_longer_than_200 * 100).toFixed(0)}%.
              Обучение {summary.data.train.count.toLocaleString("ru-RU")}, валидация{" "}
              {summary.data.val.count.toLocaleString("ru-RU")}, тест {summary.data.test.count.toLocaleString("ru-RU")}.
            </p>
          </div>
        </aside>
      </main>
    </div>
  );
}

function Stat({ label, value, detail }: { label: string; value: string; detail: string }) {
  return (
    <div className="rounded-xl bg-card px-4 py-3 ring-1 ring-foreground/10">
      <dt className="text-xs tracking-wide text-muted-foreground uppercase">{label}</dt>
      <dd className="font-heading mt-1 text-2xl tracking-tight">{value}</dd>
      <p className="mt-1 text-xs text-muted-foreground">{detail}</p>
    </div>
  );
}

function formatDuration(seconds: number): string {
  if (seconds < 90) return `${Math.round(seconds)} с`;
  const minutes = Math.floor(seconds / 60);
  const rest = Math.round(seconds % 60);
  return rest === 0 ? `${minutes} мин` : `${minutes} мин ${rest} с`;
}
