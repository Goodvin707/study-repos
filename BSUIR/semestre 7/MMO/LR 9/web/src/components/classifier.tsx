"use client";

import { useState } from "react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Textarea } from "@/components/ui/textarea";

const EXAMPLES = [
  {
    title: "Прямая похвала",
    text: "This is a wonderful film. I really enjoyed every minute of it. The cast is excellent and the story is beautiful. I will watch it again.",
  },
  {
    title: "Прямая ругань",
    text: "This is a terrible movie. The acting is awful, the plot is boring, and I wasted two hours of my life. Do not watch it.",
  },
  {
    title: "Отрицание",
    text: "This is not a good movie. I did not like it at all. Nothing about it works.",
  },
  {
    title: "Сарказм",
    text: "Oh great, another masterpiece. I absolutely loved sitting through two hours of nothing. Brilliant.",
  },
];

type Prediction = {
  label_ru: string;
  probability_positive: number;
  tokens: number;
  tokens_oov: number;
  truncated: boolean;
  model: string;
};

export function Classifier({ model }: { model: string }) {
  const [text, setText] = useState(EXAMPLES[0].text);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<Prediction | null>(null);

  async function submit(nextText?: string) {
    const value = (nextText ?? text).trim();
    if (value.length < 2) {
      setError("Нужен текст отзыва.");
      return;
    }
    setPending(true);
    setError(null);
    try {
      const response = await fetch("/backend/predict", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text: value }),
      });
      if (!response.ok) {
        throw new Error(response.status === 503 ? "Модель ещё не загружена." : "Сервер классификации не ответил.");
      }
      setResult((await response.json()) as Prediction);
    } catch {
      setError("Классификатор недоступен. Из корня репозитория запустите python serve.py и обновите страницу.");
    } finally {
      setPending(false);
    }
  }

  const positive = (result?.probability_positive ?? 0) >= 0.5;
  const tone = positive ? "#166534" : "#9f1239";

  return (
    <Card id="proverka" className="scroll-mt-24">
      <CardHeader>
        <CardTitle className="font-heading text-2xl">Проверить свой отзыв</CardTitle>
        <CardDescription>
          Текст на английском: словарь обучен на IMDB. Сейчас отвечает модель{" "}
          <span className="font-medium text-foreground">{model}</span>, порог класса 0.5.
        </CardDescription>
      </CardHeader>
      <CardContent className="flex flex-col gap-4">
        <div className="flex flex-wrap gap-2">
          {EXAMPLES.map((example) => (
            <Button
              key={example.title}
              type="button"
              variant="outline"
              onClick={() => {
                setText(example.text);
                void submit(example.text);
              }}
            >
              {example.title}
            </Button>
          ))}
        </div>
        <label htmlFor="review" className="sr-only">
          Текст отзыва на английском
        </label>
        <Textarea
          id="review"
          name="review"
          value={text}
          onChange={(event) => setText(event.target.value)}
          className="min-h-36 text-base leading-relaxed"
          placeholder="An English review…"
        />
        <div className="flex flex-wrap items-center gap-3">
          <Button type="button" disabled={pending} onClick={() => void submit()}>
            {pending ? "Считаю…" : "Оценить тональность"}
          </Button>
          {error ? <p className="text-sm text-destructive">{error}</p> : null}
        </div>
        {result ? (
          <div className="rounded-xl bg-muted/70 p-4">
            <div className="flex flex-wrap items-baseline justify-between gap-2">
              <p className="font-heading text-xl" style={{ color: tone }}>
                {result.label_ru}
              </p>
              <p className="text-sm text-muted-foreground">
                P(positive) = {result.probability_positive.toFixed(3)}
              </p>
            </div>
            <div className="mt-3 h-2 overflow-hidden rounded-full bg-background">
              <div
                className="h-full rounded-full"
                style={{ width: `${Math.round(result.probability_positive * 100)}%`, background: tone }}
              />
            </div>
            <div className="mt-3 flex flex-wrap gap-2">
              <Badge variant="secondary">{result.tokens} токенов</Badge>
              <Badge variant="secondary">{result.tokens_oov} вне словаря</Badge>
              {result.truncated ? <Badge variant="outline">хвост обрезан до maxlen</Badge> : null}
            </div>
          </div>
        ) : null}
      </CardContent>
    </Card>
  );
}
