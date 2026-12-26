import { Suspense, type ReactNode } from "react";
import Shell from "@/components/shell";

export default function Layout({ children }: { children: ReactNode }) {
  return <Suspense fallback={<p className="p-10">Cargando la plataforma…</p>}><Shell>{children}</Shell></Suspense>;
}
