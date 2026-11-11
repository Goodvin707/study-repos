import type { Metadata } from "next";
import { Source_Sans_3, Source_Serif_4 } from "next/font/google";

import "./globals.css";

const sans = Source_Sans_3({
  subsets: ["latin", "cyrillic"],
  variable: "--font-sans",
});

const serif = Source_Serif_4({
  subsets: ["latin", "cyrillic"],
  variable: "--font-serif",
});

export const metadata: Metadata = {
  title: "Лабораторная: CNN на CIFAR-10",
  description:
    "Свёрточная сеть на CIFAR-10, сравнение архитектуры и оптимизаторов Adam, AdamW и AMSGrad.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="ru">
      <body className={`${sans.variable} ${serif.variable} ${sans.className} antialiased`}>
        {children}
      </body>
    </html>
  );
}
