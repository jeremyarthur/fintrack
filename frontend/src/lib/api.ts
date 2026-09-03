const ROOT: string = (import.meta.env.VITE_API_BASE as string | undefined) || "/api";
const TOKEN_KEY = "fintrack_token";

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function setToken(token: string | null): void {
  if (token) localStorage.setItem(TOKEN_KEY, token);
  else localStorage.removeItem(TOKEN_KEY);
}

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

async function extractError(res: Response): Promise<string> {
  try {
    const data = await res.json();
    if (Array.isArray(data.detail)) {
      return data.detail.map((d: { msg?: string }) => d.msg ?? "error").join(", ");
    }
    if (data.detail) return String(data.detail);
  } catch {
    /* cuerpo no JSON */
  }
  return `Error ${res.status}`;
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(options.headers as Record<string, string> | undefined),
  };
  const token = getToken();
  if (token) headers["Authorization"] = `Bearer ${token}`;

  const res = await fetch(ROOT + path, { ...options, headers });
  if (res.status === 401) {
    setToken(null);
    if (window.location.pathname !== "/login") window.location.href = "/login";
    throw new ApiError(401, "Sesión caducada");
  }
  if (!res.ok) {
    throw new ApiError(res.status, await extractError(res));
  }
  if (res.status === 204) return undefined as T;
  return (await res.json()) as T;
}

export const api = {
  get: <T>(path: string) => request<T>(path),
  post: <T>(path: string, body?: unknown) =>
    request<T>(path, { method: "POST", body: body === undefined ? undefined : JSON.stringify(body) }),
  patch: <T>(path: string, body: unknown) => request<T>(path, { method: "PATCH", body: JSON.stringify(body) }),
  delete: (path: string) => request<void>(path, { method: "DELETE" }),
};

export interface BulkResult {
  updated: number;
  skipped: number;
}

export async function deleteMany(ids: number[]): Promise<BulkResult> {
  return request<BulkResult>("/transactions/bulk-delete", {
    method: "POST",
    body: JSON.stringify({ ids }),
  });
}

export async function updateMany(
  ids: number[],
  updates: { category_id?: number | null; kind?: "income" | "expense" }
): Promise<BulkResult> {
  return request<BulkResult>("/transactions/bulk", {
    method: "PATCH",
    body: JSON.stringify({ ids, ...updates }),
  });
}

export async function login(username: string, password: string): Promise<void> {
  const data = await authRequest("/auth/login", { username, password });
  setToken(data.access_token);
}

export async function register(username: string, password: string): Promise<void> {
  const data = await authRequest("/auth/register", { username, password });
  setToken(data.access_token);
}

async function authRequest(path: string, body: { username: string; password: string }) {
  const res = await fetch(ROOT + path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  const data = await res.json().catch(() => null);
  if (!res.ok) {
    throw new Error(data?.detail ?? "No se pudo completar la operación");
  }
  return data;
}

export async function uploadCsv(file: File) {
  const form = new FormData();
  form.append("file", file);
  const headers: Record<string, string> = {};
  const token = getToken();
  if (token) headers["Authorization"] = `Bearer ${token}`;
  const res = await fetch(ROOT + "/import/csv", { method: "POST", headers, body: form });
  const data = await res.json().catch(() => null);
  if (!res.ok) throw new Error(data?.detail ?? "No se pudo importar el archivo");
  return data;
}

export function downloadFile(path: string, filename: string): void {
  const token = getToken();
  fetch(ROOT + path, { headers: token ? { Authorization: `Bearer ${token}` } : {} })
    .then(async (res) => {
      if (!res.ok) throw new Error(await extractError(res));
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = filename;
      a.click();
      URL.revokeObjectURL(url);
    })
    .catch((err) => alert(err instanceof Error ? err.message : "No se pudo descargar"));
}

export async function fetchBillingStatus(): Promise<import("./types").BillingStatus> {
  return request<import("./types").BillingStatus>("/billing/status");
}

export async function startCheckout(plan: "monthly" | "yearly"): Promise<string> {
  const data = await request<import("./types").CheckoutOut>("/billing/checkout", {
    method: "POST",
    body: JSON.stringify({ plan }),
  });
  return data.checkout_url;
}

export async function fetchMe(): Promise<import("./types").UserMe> {
  return request<import("./types").UserMe>("/me");
}