"use client";

import { createContext, useCallback, useContext, useMemo, useState, type ReactNode } from "react";

import { useApi, type ApiState } from "@/hooks/use-api";
import { api, errorMessage } from "@/lib/api";
import type { AssistantAnswer, AssistantStatus } from "@/types/api";

export type Turn = { id: number; question: string; answer?: AssistantAnswer; error?: string };

export interface AssistantState {
  turns: Turn[];
  busy: boolean;
  ask: (question: string) => Promise<void>;
  clear: () => void;
  status: ApiState<AssistantStatus>;
  useLlm: boolean;
  setUseLlm: (v: boolean) => void;
  /** Start fetching assistant status (Ollama check, suggestions). Idempotent. */
  activate: () => void;
  panelOpen: boolean;
  setPanelOpen: (open: boolean) => void;
}

const AssistantContext = createContext<AssistantState | null>(null);

/**
 * One conversation shared by the floating panel and the full /assistant page. It lives in the app
 * shell, so it survives navigation between pages (it is not persisted across reloads). Status is
 * fetched only once the assistant is first used, so ordinary page loads do not probe the LLM.
 */
export function AssistantProvider({ children }: { children: ReactNode }) {
  const [turns, setTurns] = useState<Turn[]>([]);
  const [busy, setBusy] = useState(false);
  const [useLlm, setUseLlm] = useState(true);
  const [panelOpen, setPanelOpenState] = useState(false);
  const [activated, setActivated] = useState(false);
  const status = useApi<AssistantStatus>(activated ? "/assistant/status" : null);
  const llmAvailable = !!status.data?.available;

  const ask = useCallback(async (question: string) => {
    const q = question.trim();
    if (q.length < 3 || busy) return;
    const id = Date.now();
    setTurns((t) => [...t, { id, question: q }]);
    setBusy(true);
    try {
      const { data } = await api.post<AssistantAnswer>("/assistant/ask", { question: q, use_llm: useLlm && llmAvailable });
      setTurns((t) => t.map((x) => (x.id === id ? { ...x, answer: data } : x)));
    } catch (e) {
      setTurns((t) => t.map((x) => (x.id === id ? { ...x, error: errorMessage(e) } : x)));
    } finally {
      setBusy(false);
    }
  }, [busy, useLlm, llmAvailable]);

  const clear = useCallback(() => setTurns([]), []);
  const activate = useCallback(() => setActivated(true), []);
  const setPanelOpen = useCallback((open: boolean) => {
    if (open) setActivated(true);
    setPanelOpenState(open);
  }, []);

  const value = useMemo<AssistantState>(
    () => ({ turns, busy, ask, clear, status, useLlm, setUseLlm, activate, panelOpen, setPanelOpen }),
    [turns, busy, ask, clear, status, useLlm, activate, panelOpen, setPanelOpen],
  );
  return <AssistantContext.Provider value={value}>{children}</AssistantContext.Provider>;
}

export function useAssistant(): AssistantState {
  const ctx = useContext(AssistantContext);
  if (!ctx) throw new Error("useAssistant must be used inside <AssistantProvider>");
  return ctx;
}
