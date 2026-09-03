import { useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { uploadCsv } from "../lib/api";
import type { ImportResult } from "../lib/types";

const SAMPLE = `fecha,descripcion,monto,categoria,tipo
2026-08-01,Salario agosto,1500.00,Trabajo,ingreso
2026-08-02,Supermercado,-85.43,
2026-08-03,Gasolina,-30.00,Transporte,gasto
2026-08-05,Cine y cena,-45.00,Ocio,gasto`;

export default function Import() {
  const inputRef = useRef<HTMLInputElement>(null);
  const navigate = useNavigate();
  const [result, setResult] = useState<ImportResult | null>(null);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [uploading, setUploading] = useState(false);

  const downloadSample = () => {
    const blob = new Blob([SAMPLE], { type: "text/csv;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "fintrack-ejemplo.csv";
    a.click();
    URL.revokeObjectURL(url);
  };

  const onFile = async (file: File | undefined | null) => {
    if (!file) return;
    setError("");
    setMessage("");
    setUploading(true);
    try {
      const data = (await uploadCsv(file)) as ImportResult;
      setResult(data);
      if (data.created > 0 && data.month && data.year) {
        const mes = `${data.year}-${String(data.month).padStart(2, "0")}`;
        setMessage(
          `Se importaron ${data.created} movimiento${data.created === 1 ? "" : "s"} del mes ${mes}.`
        );
      }
      if (inputRef.current) inputRef.current.value = "";
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudo importar");
    } finally {
      setUploading(false);
    }
  };

  const goToMonth = () => {
    if (result?.month && result?.year) {
      const mes = `${result.year}-${String(result.month).padStart(2, "0")}`;
      navigate(`/?mes=${mes}`);
    } else {
      navigate("/");
    }
  };

  return (
    <div className="mx-auto max-w-2xl px-4 py-8">
      <h1 className="text-2xl font-bold">Importar movimientos</h1>
      <p className="mt-1 text-sm text-slate-400">
        Sube un CSV con las columnas <code className="rounded bg-slate-800 px-1">fecha</code>,{" "}
        <code className="rounded bg-slate-800 px-1">descripcion</code>,{" "}
        <code className="rounded bg-slate-800 px-1">monto</code> y opcionalmente{" "}
        <code className="rounded bg-slate-800 px-1">categoria</code> y{" "}
        <code className="rounded bg-slate-800 px-1">tipo</code> (ingreso / gasto). Acepta comas o
        puntos y comas; los montos negativos se toman como gastos.
      </p>

      <button
        onClick={downloadSample}
        className="mt-4 rounded-lg border border-slate-700 px-3 py-1.5 text-sm text-slate-200 hover:border-indigo-500"
      >
        Descargar CSV de ejemplo
      </button>

      {message && (
        <div className="mt-4 rounded-lg bg-emerald-500/10 px-4 py-3 text-sm text-emerald-300">
          <p>{message}</p>
          {result && result.created > 0 && (
            <button onClick={goToMonth} className="mt-2 rounded-lg bg-indigo-500 px-3 py-1.5 text-xs font-semibold text-white hover:bg-indigo-400">
              Ver en el dashboard →
            </button>
          )}
        </div>
      )}
      {error && <p className="mt-4 rounded-lg bg-red-500/10 px-4 py-3 text-sm text-red-400">{error}</p>}

      <label className="mt-6 block cursor-pointer rounded-2xl border border-dashed border-slate-700 bg-slate-900 p-10 text-center hover:border-indigo-500">
        <input
          ref={inputRef}
          type="file"
          accept=".csv,text/csv"
          className="hidden"
          onChange={(e) => onFile(e.target.files?.[0])}
        />
        {uploading ? (
          <span className="text-sm text-slate-400">Procesando…</span>
        ) : (
          <span className="text-sm text-slate-300">
            Selecciona un archivo CSV para importarlo
          </span>
        )}
      </label>

      {result && (
        <div className="mt-6 rounded-2xl border border-slate-800 bg-slate-900 p-6">
          <h2 className="font-semibold">Resultado</h2>
          <p className="mt-2 text-sm text-slate-300">
            {result.created} transacción{result.created === 1 ? "" : "es"} importada
            {result.created === 1 ? "" : "s"}.
          </p>
          {result.errors.length > 0 && (
            <ul className="mt-3 space-y-1 text-sm text-amber-400">
              {result.errors.map((err, i) => (
                <li key={i}>{err}</li>
              ))}
            </ul>
          )}
        </div>
      )}
    </div>
  );
}
