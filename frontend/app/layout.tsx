import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "duFood — AI Recipe Assistant",
  description: "Busca semântica de receitas com IA de última geração.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="pt-BR">
      <body>{children}</body>
    </html>
  );
}
