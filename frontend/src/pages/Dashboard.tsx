import { useCallback, useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { api, deleteMany, downloadFile, fetchMe, updateMany } from "../lib/api";
import { currentMonth, formatDate, money, monthLabel, today } from "../lib/format";
import type { Category, Summary, Transaction, UserMe } from "../lib/types";
import AdBanner from "../components/AdBanner";

interface FormState {
  id: number | null;
  date: string;
  kind: "income" | "expense";
  amount: string;
  description: string;
  category_id: string;
}

const EMPTY_FORM: FormState = {
  id: null,
  date: today(),
  kind: "income",
  amount: "",
  description: "",
  category_id: "",
};

export default function Dashboard() {
  const [searchParams] = useSearchParams();
  const [month, setMonth] = useState(searchParams.get("mes") || currentMonth());
  const [summary, setSummary] = useState<Summary | null>(null);
  const [transactions, setTransactions] = useState<Transaction[]>([]);
  const [categories, setCategories] = useState<Category[]>([]);
  const [form, setForm] = useState<FormState>(EMPTY_FORM);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [loading, setLoading] = useState(true);
  const [me, setMe] = useState<UserMe | null>(null);
  const [selected, setSelected] = useState<Set<number>>(new Set());
  const [bulkCategory, setBulkCategory] = useState<string>("");
  const [bulkKind, setBulkKind] = useState<"" | "income" | "expense">("");

  useEffect(() => {
    fetchMe()
      .then(setMe)
      .catch(() => setMe(null));
  }, []);

  const isPremium = me?.is_premium ?? false;

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [year, mon] = month.split("-").map(Number);
      const [sum, list, cats] = await Promise.all([
        api.get<Summary>(`/summary?year=${year}&month=${mon}`),
        api.get<Transaction[]>(`/transactions?year=${year}&month=${mon}`),
        api.get<Category[]>("/categories"),
      ]);
      setSummary(sum);
      setTransactions(list);
      setCategories(cats);
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudieron cargar los datos");
    } finally {
      setLoading(false);
    }
  }, [month]);

  useEffect(() => {
    load();
  }, [load]);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setMessage("");
    const payload = {
      date: form.date,
      kind: form.kind,
      amount: parseFloat(form.amount.replace(",", ".")),
      description: form.description.trim(),
      category_id: form.category_id ? Number(form.category_id) : null,
    };
    if (!payload.date || isNaN(payload.amount) || payload.amount <= 0) {
      setError("Fecha y monto válidos son obligatorios");
      return;
    }
    try {
      if (form.id) await api.patch(`/transactions/${form.id}`, payload);
      else await api.post("/transactions", payload);
      setForm(EMPTY_FORM);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudo guardar");
    }
  };

  const edit = (tx: Transaction) => {
    setForm({
      id: tx.id,
      date: tx.date,
      kind: tx.kind,
      amount: String(tx.amount),
      description: tx.description,
      category_id: tx.category_id ? String(tx.category_id) : "",
    });
    window.scrollTo({ top: 0, behavior: "smooth" });
  };

  const remove = async (id: number) => {
    if (!window.confirm("¿Eliminar esta transacción?")) return;
    try {
      await api.delete(`/transactions/${id}`);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudo eliminar");
    }
  };

  const toggleSelect = (id: number) => {
    setSelected((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  };

  const toggleSelectAll = () => {
    setSelected((prev) => {
      const ids = transactions.map((t) => t.id);
      const allSelected = ids.length > 0 && ids.every((id) => prev.has(id));
      return allSelected ? new Set<number>() : new Set(ids);
    });
  };

  const clearSelection = () => setSelected(new Set());

  const removeMany = async () => {
    const n = selected.size;
    if (n === 0) return;
    if (!window.confirm(`¿Eliminar ${n} transacción(es)? Esta acción no se puede deshacer.`)) return;
    try {
      const res = await deleteMany([...selected]);
      clearSelection();
      setMessage(`Borradas ${res.updated} transacción(es)`);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudieron eliminar las transacciones");
    }
  };

  const applyBulk = async () => {
    if (selected.size === 0) return;
    const updates: { category_id?: number | null; kind?: "income" | "expense" } = {};
    if (bulkCategory) updates.category_id = Number(bulkCategory);
    if (bulkKind) updates.kind = bulkKind;
    if (!updates.category_id && !updates.kind) {
      setError("Elige categoría o tipo para aplicar");
      return;
    }
    try {
      const res = await updateMany([...selected], updates);
      setMessage(`Actualizadas ${res.updated} transacción(es)`);
      setBulkCategory("");
      setBulkKind("");
      clearSelection();
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudieron actualizar las transacciones");
    }
  };

  const selectedCount = selected.size;
  const allSelected = transactions.length > 0 && transactions.every((t) => selected.has(t.id));

  const maxTotal = Math.max(...(summary?.by_category ?? []).map((c) => c.total), 1);

  return (
    <div className="mx-auto max-w-6xl px-4 py-8">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold">Resumen</h1>
          <p className="text-sm text-slate-400">{monthLabel(month)}</p>
        </div>
        <div className="flex items-center gap-2">
          <input
            type="month"
            value={month}
            onChange={(e) => setMonth(e.target.value)}
            className="rounded-lg border border-slate-700 bg-slate-900 px-3 py-1.5 text-sm text-slate-200 outline-none focus:border-indigo-500 [color-scheme:dark]"
          />
          <button
            onClick={() =>
              isPremium
                ? downloadFile(`/export/pdf?year=${month.slice(0, 4)}&month=${Number(month.slice(5))}`, "reporte.pdf")
                : setError("La exportación es una funcionalidad Premium. Haz clic en Premium para ver los planes.")
            }
            className="rounded-lg border border-slate-700 px-3 py-1.5 text-sm text-slate-200 hover:border-indigo-500"
          >
            PDF
          </button>
          <button
            onClick={() =>
              isPremium
                ? downloadFile(`/export/csv?year=${month.slice(0, 4)}&month=${Number(month.slice(5))}`, "movimientos.csv")
                : setError("La exportación es una funcionalidad Premium. Haz clic en Premium para ver los planes.")
            }
            className="rounded-lg border border-slate-700 px-3 py-1.5 text-sm text-slate-200 hover:border-indigo-500"
          >
            CSV
          </button>
        </div>
      </div>

      {error && (
        <p className="mt-4 rounded-lg bg-red-500/10 px-4 py-3 text-sm text-red-400">{error}</p>
      )}
      {message && (
        <p className="mt-4 rounded-lg bg-emerald-500/10 px-4 py-3 text-sm text-emerald-300">{message}</p>
      )}

      <AdBanner />

      {loading && !summary ? (
        <p className="mt-10 text-slate-400">Cargando…</p>
      ) : (
        <>
          <div className="mt-6 grid gap-4 sm:grid-cols-3">
            <div className="rounded-2xl border border-slate-800 bg-slate-900 p-5">
              <p className="text-sm text-slate-400">Ingresos</p>
              <p className="mt-1 text-2xl font-bold text-emerald-400">+ {money(summary?.income ?? 0)}</p>
            </div>
            <div className="rounded-2xl border border-slate-800 bg-slate-900 p-5">
              <p className="text-sm text-slate-400">Gastos</p>
              <p className="mt-1 text-2xl font-bold text-rose-400">- {money(summary?.expense ?? 0)}</p>
            </div>
            <div className="rounded-2xl border border-slate-800 bg-slate-900 p-5">
              <p className="text-sm text-slate-400">Balance</p>
              <p
                className={`mt-1 text-2xl font-bold ${(summary?.balance ?? 0) >= 0 ? "text-slate-100" : "text-rose-400"}`}
              >
                {money(summary?.balance ?? 0)}
              </p>
            </div>
          </div>

          <div className="mt-6 grid gap-6 lg:grid-cols-3">
            <section className="rounded-2xl border border-slate-800 bg-slate-900 p-5 lg:col-span-2">
              <h2 className="mb-4 font-semibold">
                {form.id ? "Editar transacción" : "Nueva transacción"}
              </h2>
              <form onSubmit={submit} className="grid gap-3 sm:grid-cols-5">
                <input type="date" value={form.date} onChange={(e) => setForm({ ...form, date: e.target.value })}
                  className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-200 outline-none focus:border-indigo-500 [color-scheme:dark]" />
                <select value={form.kind} onChange={(e) => setForm({ ...form, kind: e.target.value as FormState["kind"] })}
                  className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-200 outline-none focus:border-indigo-500">
                  <option value="income">Ingreso</option>
                  <option value="expense">Gasto</option>
                </select>
                <input placeholder="Monto" value={form.amount} onChange={(e) => setForm({ ...form, amount: e.target.value })}
                  inputMode="decimal"
                  className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-200 outline-none focus:border-indigo-500" />
                <input placeholder="Descripción" value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })}
                  className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-200 outline-none focus:border-indigo-500" />
                <select value={form.category_id} onChange={(e) => setForm({ ...form, category_id: e.target.value })}
                  className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-200 outline-none focus:border-indigo-500">
                  <option value="">Sin categoría</option>
                  {categories.map((c) => (
                    <option key={c.id} value={c.id}>{c.name}</option>
                  ))}
                </select>
                <div className="flex gap-2 sm:col-span-5">
                  <button type="submit"
                    className="rounded-lg bg-indigo-500 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-400">
                    {form.id ? "Guardar cambios" : "Añadir"}
                  </button>
                  {form.id && (
                    <button type="button" onClick={() => setForm(EMPTY_FORM)}
                      className="rounded-lg border border-slate-700 px-4 py-2 text-sm text-slate-300 hover:border-slate-500">
                      Cancelar
                    </button>
                  )}
                </div>
              </form>
            </section>

            <section className="rounded-2xl border border-slate-800 bg-slate-900 p-5">
              <h2 className="mb-4 font-semibold">Por categoría</h2>
              {(summary?.by_category ?? []).length === 0 ? (
                <p className="text-sm text-slate-500">Sin movimientos este mes.</p>
              ) : (
                <ul className="space-y-3">
                  {summary!.by_category.map((item) => (
                    <li key={`${item.kind}-${item.category}`}>
                      <div className="flex justify-between text-sm">
                        <span className="text-slate-200">{item.category}</span>
                        <span className={item.kind === "income" ? "text-emerald-400" : "text-rose-400"}>
                          {item.kind === "income" ? "+" : "-"} {money(item.total)}
                        </span>
                      </div>
                      <div className="mt-1 h-1.5 rounded-full bg-slate-800">
                        <div
                          className={`h-1.5 rounded-full ${item.kind === "income" ? "bg-emerald-500" : "bg-rose-500"}`}
                          style={{ width: `${Math.max(4, (item.total / maxTotal) * 100)}%` }}
                        />
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </section>
          </div>

          <section className="mt-6 overflow-hidden rounded-2xl border border-slate-800 bg-slate-900">
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="border-b border-slate-800 bg-slate-900 text-xs uppercase text-slate-400">
                  <tr>
                    <th className="w-10 px-4 py-3">
                      <input
                        type="checkbox"
                        checked={allSelected}
                        ref={(el) => {
                          if (el) el.indeterminate = !allSelected && selectedCount > 0;
                        }}
                        onChange={toggleSelectAll}
                        className="h-4 w-4 accent-indigo-500"
                        aria-label="Seleccionar todo"
                      />
                    </th>
                    <th className="px-4 py-3 font-medium">Fecha</th>
                    <th className="px-4 py-3 font-medium">Descripción</th>
                    <th className="px-4 py-3 font-medium">Categoría</th>
                    <th className="px-4 py-3 font-medium">Tipo</th>
                    <th className="px-4 py-3 text-right font-medium">Monto</th>
                    <th className="px-4 py-3 font-medium" />
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800">
                  {transactions.length === 0 && (
                    <tr>
                      <td colSpan={7} className="px-4 py-8 text-center text-slate-500">
                        No hay transacciones este mes.
                      </td>
                    </tr>
                  )}
                  {transactions.map((tx) => (
                    <tr key={tx.id} className="hover:bg-slate-800/40">
                      <td className="px-4 py-3">
                        <input
                          type="checkbox"
                          checked={selected.has(tx.id)}
                          onChange={() => toggleSelect(tx.id)}
                          className="h-4 w-4 accent-indigo-500"
                          aria-label={`Seleccionar ${tx.description || "transacción"}`}
                        />
                      </td>
                      <td className="whitespace-nowrap px-4 py-3 text-slate-400">{formatDate(tx.date)}</td>
                      <td className="px-4 py-3 text-slate-200">{tx.description || "-"}</td>
                      <td className="px-4 py-3 text-slate-400">
                        {categories.find((c) => c.id === tx.category_id)?.name ?? "-"}
                      </td>
                      <td className="px-4 py-3">
                        <span
                          className={`rounded-full px-2 py-0.5 text-xs font-medium ${
                            tx.kind === "income"
                              ? "bg-emerald-500/10 text-emerald-400"
                              : "bg-rose-500/10 text-rose-400"
                          }`}
                        >
                          {tx.kind === "income" ? "Ingreso" : "Gasto"}
                        </span>
                      </td>
                      <td className={`whitespace-nowrap px-4 py-3 text-right font-semibold ${tx.kind === "income" ? "text-emerald-400" : "text-rose-400"}`}>
                        {tx.kind === "income" ? "+ " : "- "}
                        {money(tx.amount)}
                      </td>
                      <td className="whitespace-nowrap px-4 py-3 text-right">
                        <button onClick={() => edit(tx)}
                          className="mr-2 rounded border border-slate-700 px-2 py-1 text-xs text-slate-300 hover:border-indigo-500">
                          Editar
                        </button>
                        <button onClick={() => remove(tx.id)}
                          className="rounded border border-slate-700 px-2 py-1 text-xs text-slate-300 hover:border-rose-500 hover:text-rose-400">
                          Borrar
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>

          {selectedCount > 0 && (
            <div className="fixed inset-x-0 bottom-0 z-40 border-t border-slate-700 bg-slate-900/95 p-3 backdrop-blur">
              <div className="mx-auto flex max-w-6xl flex-wrap items-center gap-3">
                <span className="text-sm font-semibold text-slate-200">
                  {selectedCount} seleccionada{selectedCount !== 1 ? "s" : ""}
                </span>
                <div className="flex flex-wrap items-center gap-2">
                  <select
                    value={bulkKind}
                    onChange={(e) => setBulkKind(e.target.value as "" | "income" | "expense")}
                    className="rounded-lg border border-slate-700 bg-slate-950 px-2 py-1.5 text-sm text-slate-200 outline-none focus:border-indigo-500"
                  >
                    <option value="">Tipo…</option>
                    <option value="income">Convertir en ingreso</option>
                    <option value="expense">Convertir en gasto</option>
                  </select>
                  <select
                    value={bulkCategory}
                    onChange={(e) => setBulkCategory(e.target.value)}
                    className="rounded-lg border border-slate-700 bg-slate-950 px-2 py-1.5 text-sm text-slate-200 outline-none focus:border-indigo-500"
                  >
                    <option value="">Categoría…</option>
                    {categories.map((c) => (
                      <option key={c.id} value={c.id}>{c.name}</option>
                    ))}
                  </select>
                  <button
                    onClick={applyBulk}
                    className="rounded-lg bg-indigo-500 px-3 py-1.5 text-sm font-semibold text-white hover:bg-indigo-400"
                  >
                    Aplicar cambios
                  </button>
                </div>
                <button
                  onClick={removeMany}
                  className="rounded-lg bg-rose-600 px-3 py-1.5 text-sm font-semibold text-white hover:bg-rose-500"
                >
                  Borrar selección
                </button>
                <button
                  onClick={clearSelection}
                  className="ml-auto rounded-lg border border-slate-700 px-3 py-1.5 text-sm text-slate-300 hover:border-slate-500"
                >
                  Cancelar
                </button>
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );
}