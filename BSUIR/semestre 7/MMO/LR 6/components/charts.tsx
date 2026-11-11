import { fmt, pct } from "@/lib/format";

const INK = "#1d1a16";
const MUTED = "#6d655c";
const GRID = "#e0d8cc";
const FOREST = "#1e4d3a";
const COPPER = "#8a4630";

export const SERIES_COLORS = ["#3d5a80", "#1e4d3a", "#6e5b3c", "#8a4630", "#8c3d4a"];

type Point = { x: number; y: number };

export type LineSeries = {
  name: string;
  color: string;
  values: Point[];
};

type Marker = { x: number; y: number; color: string };

function ticks(min: number, max: number, count: number): number[] {
  if (count < 2) return [min];
  return Array.from({ length: count }, (_, index) => min + ((max - min) * index) / (count - 1));
}

function tickLabel(value: number, min: number, max: number): string {
  const span = Math.abs(max - min);
  const digits = span > 40 ? 0 : span > 2 ? 1 : 2;
  return value.toLocaleString("ru-RU", {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  });
}

export function LineChart({
  title,
  caption,
  xLabel,
  yLabel,
  series,
  xDomain,
  yDomain,
  markers = [],
  diagonal = false,
}: {
  title: string;
  caption: string;
  xLabel: string;
  yLabel: string;
  series: LineSeries[];
  xDomain?: [number, number];
  yDomain?: [number, number];
  markers?: Marker[];
  diagonal?: boolean;
}) {
  const width = 720;
  const height = 380;
  const margin = { top: 16, right: 16, bottom: 48, left: 58 };
  const innerWidth = width - margin.left - margin.right;
  const innerHeight = height - margin.top - margin.bottom;
  const xs = series.flatMap((item) => item.values.map((point) => point.x));
  const ys = series.flatMap((item) => item.values.map((point) => point.y));
  const xMin = xDomain?.[0] ?? Math.min(...xs);
  const xMax = xDomain?.[1] ?? Math.max(...xs);
  const ySpan = Math.max(...ys) - Math.min(...ys) || 0.05;
  const yMin = yDomain?.[0] ?? Math.min(...ys) - ySpan * 0.08;
  const yMax = yDomain?.[1] ?? Math.max(...ys) + ySpan * 0.08;
  const xOf = (value: number) =>
    margin.left + ((value - xMin) / (xMax - xMin || 1)) * innerWidth;
  const yOf = (value: number) =>
    margin.top + (1 - (value - yMin) / (yMax - yMin || 1)) * innerHeight;
  const xTicks = ticks(xMin, xMax, 5);
  const yTicks = ticks(yMin, yMax, 5);

  return (
    <figure className="space-y-3">
      <figcaption>
        <h3 className="font-serif text-xl">{title}</h3>
      </figcaption>
      <svg
        viewBox={`0 0 ${width} ${height}`}
        className="h-auto w-full font-sans"
        role="img"
        aria-label={title}
      >
        {yTicks.map((tick) => (
          <g key={`y-${tick}`}>
            <line
              x1={margin.left}
              x2={width - margin.right}
              y1={yOf(tick)}
              y2={yOf(tick)}
              stroke={GRID}
            />
            <text
              x={margin.left - 8}
              y={yOf(tick) + 4}
              textAnchor="end"
              fill={MUTED}
              fontSize="12"
            >
              {tickLabel(tick, yMin, yMax)}
            </text>
          </g>
        ))}
        {xTicks.map((tick) => (
          <text
            key={`x-${tick}`}
            x={xOf(tick)}
            y={height - margin.bottom + 20}
            textAnchor="middle"
            fill={MUTED}
            fontSize="12"
          >
            {tickLabel(tick, xMin, xMax)}
          </text>
        ))}
        {diagonal ? (
          <line
            x1={xOf(xMin)}
            y1={yOf(yMin)}
            x2={xOf(xMax)}
            y2={yOf(yMax)}
            stroke="#b7afa4"
            strokeDasharray="4 4"
          />
        ) : null}
        {series.map((item) => (
          <polyline
            key={item.name}
            fill="none"
            stroke={item.color}
            strokeWidth="2.2"
            points={item.values
              .map((point) => `${xOf(point.x).toFixed(1)},${yOf(point.y).toFixed(1)}`)
              .join(" ")}
          />
        ))}
        {markers.map((marker) => (
          <circle
            key={`${marker.color}-${marker.x}`}
            cx={xOf(marker.x)}
            cy={yOf(marker.y)}
            r="4"
            fill={marker.color}
            stroke="#fbf8f2"
            strokeWidth="1.5"
          />
        ))}
        <text
          x={margin.left + innerWidth / 2}
          y={height - 8}
          textAnchor="middle"
          fill={INK}
          fontSize="13"
        >
          {xLabel}
        </text>
        <text
          x="16"
          y={margin.top + innerHeight / 2}
          textAnchor="middle"
          fill={INK}
          fontSize="13"
          transform={`rotate(-90 16 ${margin.top + innerHeight / 2})`}
        >
          {yLabel}
        </text>
      </svg>
      <ul className="flex flex-wrap gap-x-4 gap-y-2 text-sm">
        {series.map((item) => (
          <li key={item.name} className="flex items-center gap-2">
            <span
              className="inline-block h-2.5 w-2.5 rounded-full"
              style={{ backgroundColor: item.color }}
            />
            {item.name}
          </li>
        ))}
      </ul>
      <p className="text-sm leading-relaxed text-muted">{caption}</p>
    </figure>
  );
}

export function BarList({
  title,
  caption,
  rows,
  formatValue,
  color = FOREST,
}: {
  title: string;
  caption: string;
  rows: { label: string; value: number; note?: string }[];
  formatValue: (value: number) => string;
  color?: string;
}) {
  const max = Math.max(...rows.map((row) => row.value), 0.0001);
  return (
    <figure className="space-y-3">
      <figcaption>
        <h3 className="font-serif text-xl">{title}</h3>
      </figcaption>
      <div className="space-y-3">
        {rows.map((row) => (
          <div key={row.label}>
            <div className="flex items-baseline justify-between gap-4 text-sm">
              <span>{row.label}</span>
              <span className="shrink-0 tabular-nums text-muted">
                {formatValue(row.value)}
                {row.note ? ` · ${row.note}` : ""}
              </span>
            </div>
            <div className="mt-1 h-2 bg-line">
              <div
                className="h-full"
                style={{
                  width: `${(Math.max(0, row.value) / max) * 100}%`,
                  backgroundColor: color,
                }}
              />
            </div>
          </div>
        ))}
      </div>
      <p className="text-sm leading-relaxed text-muted">{caption}</p>
    </figure>
  );
}

export function ClassSexChart({
  rows,
}: {
  rows: { pclass: number; sex: string; survived_rate: number; count: number }[];
}) {
  const width = 720;
  const height = 320;
  const margin = { top: 16, right: 16, bottom: 48, left: 52 };
  const innerWidth = width - margin.left - margin.right;
  const innerHeight = height - margin.top - margin.bottom;
  const classes = [1, 2, 3];
  const groupWidth = innerWidth / classes.length;
  const barWidth = 28;
  const yOf = (rate: number) => margin.top + (1 - rate) * innerHeight;
  const yTicks = [0, 0.25, 0.5, 0.75, 1];

  return (
    <figure className="space-y-3">
      <figcaption>
        <h3 className="font-serif text-xl">Доля выживших по полу и классу билета</h3>
      </figcaption>
      <svg viewBox={`0 0 ${width} ${height}`} className="h-auto w-full" role="img" aria-label="Доля выживших по полу и классу билета">
        {yTicks.map((tick) => (
          <g key={tick}>
            <line
              x1={margin.left}
              x2={width - margin.right}
              y1={yOf(tick)}
              y2={yOf(tick)}
              stroke={GRID}
            />
            <text x={margin.left - 8} y={yOf(tick) + 4} textAnchor="end" fill={MUTED} fontSize="12">
              {pct(tick, 0)}
            </text>
          </g>
        ))}
        {classes.map((pclass, index) => {
          const center = margin.left + groupWidth * index + groupWidth / 2;
          return (
            <g key={pclass}>
              {(["female", "male"] as const).map((sex, sexIndex) => {
                const row = rows.find((item) => item.pclass === pclass && item.sex === sex);
                const rate = row?.survived_rate ?? 0;
                const x = center + (sexIndex === 0 ? -barWidth - 4 : 4);
                return (
                  <rect
                    key={sex}
                    x={x}
                    y={yOf(rate)}
                    width={barWidth}
                    height={margin.top + innerHeight - yOf(rate)}
                    fill={sex === "female" ? FOREST : COPPER}
                  />
                );
              })}
              <text
                x={center}
                y={height - 16}
                textAnchor="middle"
                fill={INK}
                fontSize="13"
              >
                {pclass} класс
              </text>
            </g>
          );
        })}
        <text
          x="16"
          y={margin.top + innerHeight / 2}
          textAnchor="middle"
          fill={INK}
          fontSize="13"
          transform={`rotate(-90 16 ${margin.top + innerHeight / 2})`}
        >
          Доля выживших
        </text>
      </svg>
      <ul className="flex gap-4 text-sm">
        <li className="flex items-center gap-2">
          <span className="inline-block h-2.5 w-2.5" style={{ backgroundColor: FOREST }} />
          Женщины
        </li>
        <li className="flex items-center gap-2">
          <span className="inline-block h-2.5 w-2.5" style={{ backgroundColor: COPPER }} />
          Мужчины
        </li>
      </ul>
      <p className="text-sm leading-relaxed text-muted">
        Вся выборка OpenML Titanic, 1309 пассажиров, до разбиения на обучение и контроль. Точные доли и численности — в таблице ниже.
      </p>
    </figure>
  );
}

export function metricTone(after: number, before: number): string {
  const delta = after - before;
  if (Math.abs(delta) < 0.005) return "text-muted";
  return delta > 0 ? "text-forest" : "text-copper";
}

export function formatMetric(value: number | null): string {
  return value == null ? "—" : fmt(value);
}
