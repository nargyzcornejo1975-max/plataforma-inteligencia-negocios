"use client";
import { useQueryClient } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";
import { Mark } from "@/components/shell";
import { Button, Field, Msg } from "@/components/ui";
import { send } from "@/lib/api";

export default function Login() {
  const router = useRouter(), qc = useQueryClient();
  const [error, setError] = useState<Error | null>(null), [busy, setBusy] = useState(false);
  const submit = async (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    setBusy(true); setError(null);
    try {
      await send("/auth/login", Object.fromEntries(new FormData(e.currentTarget)));
      qc.clear();
      router.replace("/");
    } catch (x) { setError(x as Error); setBusy(false); }
  };
  return (
    <main className="grid min-h-screen lg:grid-cols-[minmax(340px,440px)_1fr]">
      <form onSubmit={submit} className="flex flex-col justify-center gap-4 bg-panel p-8 lg:p-12">
        <p className="flex items-center gap-2 text-lg font-semibold"><Mark />Antela</p>
        <h1>Iniciar sesión</h1>
        <Field label="Correo"><input name="email" type="email" autoComplete="username" required autoFocus /></Field>
        <Field label="Contraseña"><input name="password" type="password" autoComplete="current-password" required /></Field>
        <Msg error={error} />
        <Button kind="primary" type="submit" disabled={busy}>{busy ? "Iniciando sesión…" : "Iniciar sesión"}</Button>
      </form>
      <div className="hidden place-items-center overflow-hidden bg-canvas lg:grid" aria-hidden>
        <Mark size={440} />
      </div>
    </main>
  );
}
