import { renderHook, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

// Plain stub (not vi.fn) because some tests return promises that never settle on purpose.
type Get = (path: string, cfg: { params: Record<string, unknown> }) => Promise<{ data: unknown }>;
let impl: Get = () => new Promise(() => undefined);
const calls: Parameters<Get>[] = [];
vi.mock("@/lib/api", async (orig) => ({
  ...(await orig<typeof import("@/lib/api")>()),
  api: { get: (path: string, cfg: { params: Record<string, unknown> }) => { calls.push([path, cfg]); return impl(path, cfg); } },
}));

import { useApi } from "@/hooks/use-api";

describe("useApi", () => {
  beforeEach(() => { calls.length = 0; impl = () => new Promise(() => undefined); });

  it("loads data and exposes loading state", async () => {
    impl = async () => ({ data: { n: 1 } });
    const { result } = renderHook(() => useApi<{ n: number }>("/x", { a: 1 }));
    expect(result.current.loading).toBe(true);
    await waitFor(() => expect(result.current.data).toEqual({ n: 1 }));
    expect(result.current.loading).toBe(false);
    expect(calls[0]).toEqual(["/x", expect.objectContaining({ params: { a: 1 } })]);
  });

  it("does not fetch with a null path", () => {
    const { result } = renderHook(() => useApi("/x".length ? null : "/x"));
    expect(result.current.loading).toBe(false);
    expect(calls).toHaveLength(0);
  });

  it("never shows another path's data while the new one loads", async () => {
    impl = (path) => (path === "/machines/1" ? Promise.resolve({ data: "one" }) : new Promise(() => undefined));
    const { result, rerender } = renderHook(({ p }) => useApi<string>(p), { initialProps: { p: "/machines/1" } });
    await waitFor(() => expect(result.current.data).toBe("one"));
    rerender({ p: "/machines/7" });
    expect(result.current.data).toBeUndefined();
    expect(result.current.loading).toBe(true);
  });

  it("keeps previous data while filters for the same path change", async () => {
    impl = (_p, cfg) => (cfg.params.d === 1 ? Promise.resolve({ data: "d1" }) : new Promise(() => undefined));
    const { result, rerender } = renderHook(({ d }) => useApi<string>("/s", { d }), { initialProps: { d: 1 } });
    await waitFor(() => expect(result.current.data).toBe("d1"));
    rerender({ d: 2 });
    expect(result.current.data).toBe("d1");
    expect(result.current.loading).toBe(true);
  });
});
