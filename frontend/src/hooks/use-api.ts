"use client";

import { useCallback, useEffect, useState } from "react";

import { api, errorMessage } from "@/lib/api";

export interface ApiState<T> {
  data: T | undefined;
  error: string | null;
  loading: boolean;
  reload: () => void;
}

interface Settled<T> { key: string | null; path: string | null; data: T | undefined; error: string | null }

/**
 * Minimal data-fetching hook: GET `path` with `params`, cancel stale requests, expose reload.
 * Pass `null` as path to skip fetching. For the same path, previous data stays visible while a
 * new request (e.g. new filters) is in flight; `loading` and `error` always describe the current request.
 */
export function useApi<T>(path: string | null, params?: Record<string, unknown>): ApiState<T> {
  const [nonce, setNonce] = useState(0);
  const paramKey = JSON.stringify(params ?? {});
  const requestKey = path ? `${path}?${paramKey}#${nonce}` : null;
  const [settled, setSettled] = useState<Settled<T>>({ key: null, path: null, data: undefined, error: null });

  useEffect(() => {
    if (!path || !requestKey) return;
    const controller = new AbortController();
    api
      .get<T>(path, { params: JSON.parse(paramKey), signal: controller.signal })
      .then((r) => setSettled({ key: requestKey, path, data: r.data, error: null }))
      .catch((e) => {
        if (controller.signal.aborted) return;
        setSettled((prev) => ({ key: requestKey, path, data: prev.path === path ? prev.data : undefined, error: errorMessage(e) }));
      });
    return () => controller.abort();
  }, [path, paramKey, requestKey]);

  const reload = useCallback(() => setNonce((n) => n + 1), []);
  const current = settled.key === requestKey;
  // Keep showing previous data while filters change, but never another resource's data.
  const data = settled.path === path ? settled.data : undefined;
  return { data, error: current ? settled.error : null, loading: !!requestKey && !current, reload };
}
