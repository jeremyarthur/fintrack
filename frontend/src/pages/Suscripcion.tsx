import { useCallback, useEffect, useState } from "react";
import { fetchBillingStatus, startCheckout } from "../lib/api";
import type { BillingStatus } from "../lib/types";

export default function Suscripcion() {
  const [status, setStatus] = useState<BillingStatus | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const load = useCallback(async () => {
    try {
      setStatus(await fetchBillingStatus());
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudo cargar el estado");
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const checkout = async (plan: "monthly" | "yearly", label: string) => {
    setError("");
    setLoading(true);
    try {
      const url = await startCheckout(plan);
      window.location.href = url;
    } catch (err) {
      setError(err instanceof Error ? err.message : `No se pudo iniciar el pago de ${label}`);
      setLoading(false);
    }
  };

  const isPremium = status?.is_premium ?? false;

  return (
    <div className="mx-auto max-w-4xl px-4 py-8">
      <h1 className="text-2xl font-bold">Suscripción Premium</h1>
      <p className="mt-1 text-sm text-slate-400">
        Desbloquea transacciones ilimitadas, historial completo, exportación y más.
      </p>

      {isPremium && (
        <div className="mt-4 rounded-2xl border border-emerald-700 bg-emerald-500/10 px-5 py-4">
          <p className="text-sm font-semibold text-emerald-300">✓ Eres usuario Premium</p>
          {status?.premium_until && (
            <p className="mt-1 text-xs text-emerald-400">
              Suscripción activa hasta {new Date(status.premium_until).toLocaleDateString("es-DO")}
            </p>
          )}
        </div>
      )}

      {error && <p className="mt-4 rounded-lg bg-red-500/10 px-4 py-3 text-sm text-red-400">{error}</p>}

      <div className="mt-8 grid gap-6 md:grid-cols-2">
        <div className="rounded-2xl border border-slate-700 bg-slate-900 p-6">
          <h2 className="text-lg font-bold">Gratis</h2>
          <p className="mt-2 text-sm text-slate-400">
            Para empezar a organizar tus finanzas.
          </p>
          <ul className="mt-4 space-y-2 text-sm text-slate-300">
            <li>• 50 transacciones por mes</li>
            <li>• 5 categorías personalizadas</li>
            <li>• Historial de los últimos 3 meses</li>
            <li>• Resumen mensual con desglose</li>
          </ul>
          <p className="mt-6 text-2xl font-bold text-slate-100">$0 <span className="text-sm font-normal text-slate-400">/mes</span></p>
        </div>

        <div className="rounded-2xl border-2 border-indigo-500 bg-indigo-500/5 p-6">
          <div className="flex items-center justify-between">
            <h2 className="text-lg font-bold text-indigo-300">Premium</h2>
            <span className="rounded-full bg-indigo-500 px-3 py-1 text-xs font-semibold text-white">Recomendado</span>
          </div>
          <p className="mt-2 text-sm text-slate-400">Todo sin límites, para llevar el control completo.</p>
          <ul className="mt-4 space-y-2 text-sm text-slate-200">
            <li>• Transacciones ilimitadas</li>
            <li>• Categorías ilimitadas</li>
            <li>• Historial completo e ilimitado</li>
            <li>• Exportación de informes CSV y PDF</li>
            <li>• Sin publicidad</li>
          </ul>
          <div className="mt-6 space-y-3">
            <p className="text-2xl font-bold text-slate-100">$3 <span className="text-sm font-normal text-slate-400">/mes</span></p>
            {!isPremium && (
              <button
                onClick={() => checkout("monthly", "Premium mensual")}
                disabled={loading}
                className="w-full rounded-lg bg-indigo-500 px-4 py-2.5 text-sm font-semibold text-white hover:bg-indigo-400 disabled:opacity-60"
              >
                {loading ? "Procesando…" : "Suscribirme mensual"}
              </button>
            )}
            {!isPremium && (
              <button
                onClick={() => checkout("yearly", "Premium anual")}
                disabled={loading}
                className="w-full rounded-lg border border-indigo-500 px-4 py-2.5 text-sm font-semibold text-indigo-300 hover:bg-indigo-500/10 disabled:opacity-60"
              >
                $25 / año (ahorra 30%)
              </button>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
