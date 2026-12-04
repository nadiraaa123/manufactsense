import axios, { AxiosError } from "axios";

export const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000/api/v1";
const TOKEN_KEY = "manusense.token";

export const tokenStore = {
  get: () => (typeof window === "undefined" ? null : window.localStorage.getItem(TOKEN_KEY)),
  set: (t: string) => window.localStorage.setItem(TOKEN_KEY, t),
  clear: () => window.localStorage.removeItem(TOKEN_KEY),
};

export const api = axios.create({ baseURL: API_URL, timeout: 120_000 });

api.interceptors.request.use((config) => {
  const token = tokenStore.get();
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

type Listener = () => void;
const unauthorizedListeners = new Set<Listener>();
export function onUnauthorized(fn: Listener) {
  unauthorizedListeners.add(fn);
  return () => {
    unauthorizedListeners.delete(fn);
  };
}

api.interceptors.response.use(
  (r) => r,
  (error: AxiosError) => {
    if (error.response?.status === 401 && !error.config?.url?.includes("/auth/")) {
      tokenStore.clear();
      unauthorizedListeners.forEach((fn) => fn());
    }
    return Promise.reject(error);
  },
);

/** Turn any API/network error into a human-readable message. */
export function errorMessage(err: unknown): string {
  if (axios.isAxiosError(err)) {
    if (!err.response) return "Cannot reach the ManuSense API. Check that the backend is running.";
    const data = err.response.data as { detail?: unknown; errors?: { field: string; message: string }[] } | undefined;
    if (data?.errors?.length) return data.errors.map((e) => (e.field ? `${e.field}: ${e.message}` : e.message)).join("; ");
    if (typeof data?.detail === "string") return data.detail;
    return `Request failed (${err.response.status}).`;
  }
  return err instanceof Error ? err.message : "Unexpected error.";
}

/** Download a file endpoint (keeps the bearer token, which a plain <a href> cannot send). */
export async function downloadFile(path: string, params: Record<string, unknown> = {}): Promise<void> {
  let res;
  try {
    res = await api.get(path, { params, responseType: "blob" });
  } catch (err) {
    // Error bodies arrive as Blobs with responseType "blob"; decode so the API's message is shown.
    const data = (err as { response?: { data?: unknown } }).response?.data;
    if (data instanceof Blob) {
      try {
        const body = JSON.parse(await data.text()) as { detail?: unknown };
        if (typeof body.detail === "string") throw new Error(body.detail);
      } catch (inner) {
        if (inner instanceof Error && !(inner instanceof SyntaxError)) throw inner;
      }
    }
    throw err;
  }
  const disposition = String(res.headers["content-disposition"] ?? "");
  const match = /filename="?([^";]+)"?/.exec(disposition);
  const url = URL.createObjectURL(res.data as Blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = match?.[1] ?? "download";
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
