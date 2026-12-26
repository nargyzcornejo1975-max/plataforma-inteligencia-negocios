import "@fontsource-variable/onest/index.css";
import "@fontsource-variable/unbounded/index.css";
import "./globals.css";
import type { Metadata } from "next";
import type { ReactNode } from "react";
import Providers from "@/components/providers";

export const metadata: Metadata = { title: "Antela", description: "Inteligencia de negocio predictiva" };

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="es" suppressHydrationWarning>
      <head><script dangerouslySetInnerHTML={{ __html: `try{if(localStorage.getItem("hz-tema")==="light")document.documentElement.dataset.theme="light"}catch{}` }} /></head>
      <body><Providers>{children}</Providers></body>
    </html>
  );
}
