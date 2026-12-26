"use client";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { useApp } from "@/components/shell";
import { Button, DataTable, Field, Load, Msg, Page, Panel, Tag } from "@/components/ui";
import { get, send } from "@/lib/api";
import { stamp } from "@/lib/format";

type U = { id: number; email: string; full_name: string; role_name: string; is_active: boolean; last_login_at: string | null; branches: string[] };
type D = { users: U[]; roles: { code: string; name: string; all_branches: boolean }[] };

export default function UsersPage() {
  const a = useApp(), qc = useQueryClient(), [role, setRole] = useState("viewer");
  const q = useQuery<D>({ queryKey: ["users", a.me.company.id], queryFn: () => get("/users") });
  const done = () => qc.invalidateQueries({ queryKey: ["users"] });
  const add = useMutation({ mutationFn: (b: object) => send("/users", b), onSuccess: done });
  const upd = useMutation({ mutationFn: (u: U) => send(`/users/${u.id}`, { is_active: !u.is_active }, "PATCH"), onSuccess: done });
  const submit = (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const form = e.currentTarget, f = new FormData(form);
    add.mutate({ email: f.get("email"), full_name: f.get("full_name"), password: f.get("password"), role, branch_ids: f.getAll("b").map(Number) }, { onSuccess: () => form.reset() });
  };
  return (
    <Page title="Usuarios" note="El perfil determina los módulos visibles. Las gerencias regionales y de sucursal solo ven sus sucursales asignadas.">
      <Load q={q} h={400}>{(d) => <div className="space-y-4">
        <Panel title="Cuentas"><Msg error={upd.error} /><DataTable search name="usuarios" rows={d.users} cols={[
          { key: "n", label: "Nombre", value: (r) => r.full_name }, { key: "e", label: "Correo", value: (r) => r.email }, { key: "r", label: "Perfil", value: (r) => r.role_name },
          { key: "b", label: "Sucursales", value: (r) => r.branches.join(", ") || "Todas" }, { key: "l", label: "Último acceso", value: (r) => r.last_login_at, render: (r) => stamp(r.last_login_at) },
          { key: "s", label: "Estado", value: (r) => (r.is_active ? "Activa" : "Inactiva"), render: (r) => <Tag tone={r.is_active ? "good" : "muted"}>{r.is_active ? "Activa" : "Inactiva"}</Tag> },
          { key: "x", label: "Acción", value: () => "", render: (r) => r.id === a.me.id ? <span className="text-muted">Su cuenta</span> : <Button disabled={upd.isPending} onClick={() => upd.mutate(r)}>{r.is_active ? "Desactivar" : "Activar"}</Button> }]} /></Panel>
        <Panel title="Crear cuenta"><form onSubmit={submit} className="space-y-3">
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <Field label="Nombre completo"><input name="full_name" required minLength={2} /></Field><Field label="Correo"><input name="email" type="email" required /></Field>
            <Field label="Contraseña inicial" hint="Al menos 10 caracteres"><input name="password" type="password" autoComplete="new-password" required minLength={10} /></Field>
            <Field label="Perfil"><select value={role} onChange={(e) => setRole(e.target.value)}>{d.roles.map((r) => <option key={r.code} value={r.code}>{r.name}</option>)}</select></Field>
          </div>
          {!d.roles.find((r) => r.code === role)?.all_branches && <fieldset className="text-[13px]"><legend className="mb-1 text-muted">Sucursales asignadas</legend>
            <div className="flex flex-wrap gap-4">{a.branches.map((b) => <label key={b.id} className="flex items-center gap-1.5"><input type="checkbox" name="b" value={b.id} />{b.name}</label>)}</div></fieldset>}
          <Msg error={add.error} ok={add.isSuccess && "Cuenta creada."} /><Button kind="primary" type="submit" disabled={add.isPending}>Crear cuenta</Button>
        </form></Panel>
      </div>}</Load>
    </Page>
  );
}
