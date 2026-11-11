const GRID_LABELS: Record<string, string> = {
  n_estimators: "Число деревьев",
  max_depth: "Глубина",
  min_samples_leaf: "Минимум объектов в листе",
  max_features: "Признаков в узле",
  learning_rate: "Скорость обучения",
};

const PARAM_LABELS: Record<string, string> = {
  n_estimators: "деревья",
  max_depth: "глубина",
  min_samples_leaf: "мин. лист",
  min_samples_split: "мин. ветвление",
  max_features: "признаков в узле",
  learning_rate: "скорость",
  criterion: "критерий",
  bootstrap: "bootstrap",
  subsample: "доля подвыборки",
};

export function fmt(value: number, digits = 3): string {
  return value.toLocaleString("ru-RU", {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  });
}

export function pct(value: number, digits = 1): string {
  return value.toLocaleString("ru-RU", {
    style: "percent",
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  });
}

export function paramLabel(key: string): string {
  return GRID_LABELS[key] ?? PARAM_LABELS[key] ?? key;
}

export function paramValue(value: unknown): string {
  if (value == null) return "без ограничения";
  if (typeof value === "boolean") return value ? "да" : "нет";
  if (typeof value === "number") {
    return Number.isInteger(value)
      ? String(value)
      : value.toLocaleString("ru-RU", { maximumFractionDigits: 3 });
  }
  return String(value);
}

export function paramsLine(params: object): string {
  return Object.entries(params)
    .map(([key, value]) => `${PARAM_LABELS[key] ?? key} ${paramValue(value)}`)
    .join(", ");
}

export function signedDelta(after: number, before: number): string {
  const delta = after - before;
  const body = fmt(Math.abs(delta));
  if (delta > 0) return `+${body}`;
  if (delta < 0) return `−${body}`;
  return body;
}
