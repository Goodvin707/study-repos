import type { Metadata } from "next";
import { Source_Sans_3, Source_Serif_4 } from "next/font/google";

import "./globals.css";

const sans = Source_Sans_3({
  subsets: ["latin", "cyrillic"],
  weight: ["400", "600"],
  variable: "--font-text",
  display: "swap",
});

const serif = Source_Serif_4({
  subsets: ["latin", "cyrillic"],
  weight: ["400", "600"],
  variable: "--font-display",
  display: "swap",
});

export const metadata: Metadata = {
  title: "Случайный лес и градиентный бустинг",
  description:
    "Лабораторная работа на данных Titanic из scikit-learn: очистка, случайный лес, градиентный бустинг, GridSearchCV и важность признаков.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="ru" className={`${sans.variable} ${serif.variable}`}>
      <body className="antialiased">{children}</body>
    </html>
  );
}
