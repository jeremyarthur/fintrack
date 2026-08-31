import { useCallback, useEffect, useState } from "react";
import { api } from "../lib/api";
import type { Category } from "../lib/types";

export default function Categories() {
  const [categories, setCategories] = useState<Category[]>([]);
  const [name, setName] = useState("");
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  const load = useCallback(async () => {
    try {
      setCategories(await api.get<Category[]>("/categories"));
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudieron cargar las categorías");
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setMessage("");
    try {
      await api.post("/categories", { name: name.trim() });
      setName("");
      await load();
      setMessage("Categoría añadida");
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudo añadir");
    }
  };

  const remove = async (id: number) => {
    if (!window.confirm("¿Eliminar esta categoría? Las transacciones quedarán sin categoría.")) return;
    try {
      await api.delete(`/categories/${id}`);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudo eliminar");
    }
  };

  return (
    <div className="mx-auto max-w-2xl px-4 py-8">
      <h1 className="text-2xl font-bold">Categorías</h1>
      <p className="mt-1 text-sm text-slate-400">
        Clasifica tus movimientos para tener un desglose claro mes a mes.
      </p>

      {error && <p className="mt-4 rounded-lg bg-red-500/10 px-4 py-3 text-sm text-red-400">{error}</p>}
      {message && (
        <p className="mt-4 rounded-lg bg-emerald-500/10 px-4 py-3 text-sm text-emerald-300">{message}</p>
      )}

      <form onSubmit={submit} className="mt-6 flex gap-2">
        <input
          value={name}
          onChange={(e) => setName(e.target.value)}
          placeholder="Nueva categoría"
          required
          className="flex-1 rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-slate-200 outline-none focus:border-indigo-500"
        />
        <button
          type="submit"
          className="rounded-lg bg-indigo-500 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-400"
        >
          Añadir
        </button>
      </form>

      <ul className="mt-6 divide-y divide-slate-800 rounded-2xl border border-slate-800 bg-slate-900">
        {categories.map((category) => (
          <li key={category.id} className="flex items-center justify-between px-4 py-3">
            <span className="text-sm text-slate-200">{category.name}</span>
            <button
              onClick={() => remove(category.id)}
              className="rounded border border-slate-700 px-2 py-1 text-xs text-slate-300 hover:border-rose-500 hover:text-rose-400"
            >
              Borrar
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}