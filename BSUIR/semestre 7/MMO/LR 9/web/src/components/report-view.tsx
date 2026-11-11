"use client";

import type { ReactNode } from "react";
import type { Components } from "react-markdown";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

function plainText(node: ReactNode): string {
  if (typeof node === "string" || typeof node === "number") return String(node);
  if (Array.isArray(node)) return node.map(plainText).join("");
  if (node && typeof node === "object" && "props" in node) {
    const props = node.props as { children?: React.ReactNode };
    return plainText(props.children);
  }
  return "";
}

export function headingSlug(text: string): string {
  return text
    .toLowerCase()
    .replace(/[^\p{L}\p{N}]+/gu, "-")
    .replace(/^-|-$/g, "");
}

const components: Components = {
  h1: () => null,
  h2: ({ children }) => {
    const text = plainText(children);
    return (
      <h2 id={headingSlug(text)} className="font-heading mt-14 scroll-mt-24 text-3xl tracking-tight">
        {children}
      </h2>
    );
  },
  h3: ({ children }) => (
    <h3 className="font-heading mt-8 text-xl">{children}</h3>
  ),
  p: ({ children, node }) => {
    const elements =
      (node as { children?: Array<{ tagName?: string }> } | undefined)?.children ?? [];
    if (elements.length === 1 && elements[0]?.tagName === "img") {
      return <div className="my-2">{children}</div>;
    }
    return <p className="mt-4 leading-7 text-pretty">{children}</p>;
  },
  ul: ({ children }) => <ul className="mt-4 list-disc space-y-2 pl-5 leading-7">{children}</ul>,
  ol: ({ children }) => <ol className="mt-4 list-decimal space-y-3 pl-5 leading-7">{children}</ol>,
  li: ({ children }) => <li>{children}</li>,
  blockquote: ({ children }) => (
    <blockquote className="mt-3 border-l-2 border-primary/50 pl-4 text-[0.95rem] leading-6 text-muted-foreground">
      {children}
    </blockquote>
  ),
  a: ({ href, children }) => (
    <a href={href} className="underline decoration-primary/40 underline-offset-4">
      {children}
    </a>
  ),
  pre: ({ children }) => (
    <pre className="mt-4 overflow-x-auto rounded-xl bg-[#1c1915] p-4 text-sm leading-6 text-[#f6f1e7]">
      {children}
    </pre>
  ),
  code: ({ children, className }) => {
    if (className?.includes("language-")) {
      return <code className={className}>{children}</code>;
    }
    return <code className="rounded bg-muted px-1 py-0.5 font-mono text-[0.86em]">{children}</code>;
  },
  table: ({ children }) => (
    <div className="mt-4 overflow-x-auto rounded-xl ring-1 ring-foreground/10">
      <table className="w-full border-collapse text-sm">{children}</table>
    </div>
  ),
  th: ({ children }) => (
    <th className="border-b border-border bg-muted/70 px-3 py-2 text-left font-medium whitespace-nowrap">
      {children}
    </th>
  ),
  td: ({ children }) => (
    <td className="border-b border-border px-3 py-2 align-top whitespace-nowrap">{children}</td>
  ),
  img: ({ src, alt }) => {
    const path = typeof src === "string" ? src.replace(/^outputs\/plots\//, "/lab/plots/") : "";
    return (
      <figure className="mt-6 overflow-hidden rounded-xl bg-card ring-1 ring-foreground/10">
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img src={path} alt={alt ?? ""} className="h-auto w-full" />
        {alt ? <figcaption className="px-4 py-3 text-sm text-muted-foreground">{alt}</figcaption> : null}
      </figure>
    );
  },
};

export function ReportView({ markdown }: { markdown: string }) {
  return (
    <article className="report max-w-none">
      <ReactMarkdown remarkPlugins={[remarkGfm]} components={components}>
        {markdown}
      </ReactMarkdown>
    </article>
  );
}

export const REPORT_NAV = [
  ["1. Загрузка и предобработка данных", "1-загрузка-и-предобработка-данных"],
  ["2. Модель", "2-модель"],
  ["3. Обучение", "3-обучение"],
  ["4. Оценка качества", "4-оценка-качества"],
  ["5. Эксперименты и гиперпараметры", "5-эксперименты-и-гиперпараметры"],
  ["6. Выводы", "6-выводы"],
  ["7. Затухание градиента", "7-затухание-градиента-и-что-с-ним-делать"],
] as const;
