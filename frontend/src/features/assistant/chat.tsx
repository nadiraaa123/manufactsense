"use client";

import { AlertTriangle, ArrowUp, Bot, Database, Loader2, User } from "lucide-react";
import Link from "next/link";
import { forwardRef, useEffect, useRef, useState } from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import type { AssistantAnswer } from "@/types/api";

import { useAssistant } from "./assistant-context";

/** Scrollable conversation. `compact` stacks fact rows for narrow containers such as the floating panel. */
export function ChatThread({ compact = false, onNavigate }: { compact?: boolean; onNavigate?: () => void }) {
  const { turns, ask, status } = useAssistant();
  const endRef = useRef<HTMLDivElement>(null);
  useEffect(() => { endRef.current?.scrollIntoView({ behavior: "smooth", block: "end" }); }, [turns]);
  const suggestions = status.data?.suggestions ?? [];

  return (
    <div className={cn("min-h-0 flex-1 overflow-y-auto", compact ? "space-y-5 p-4" : "space-y-6 p-5")} aria-live="polite">
      {turns.length === 0 && (
        <div className={cn("text-center", compact ? "py-6" : "py-10")}>
          <Bot className="mx-auto size-8 text-faint" aria-hidden />
          <p className="mt-3 text-sm font-medium text-ink">Ask a question about the plant</p>
          <p className="mt-1 text-xs text-muted">Try one of these:</p>
          <div className="mx-auto mt-4 flex max-w-2xl flex-wrap justify-center gap-2">
            {suggestions.map((s) => <Button key={s} size="sm" className="h-auto min-h-8 whitespace-normal py-1.5 text-left" onClick={() => ask(s)}>{s}</Button>)}
          </div>
        </div>
      )}
      {turns.map((t) => (
        <div key={t.id} className="space-y-3">
          <div className="flex justify-end gap-2">
            <p className="max-w-[85%] rounded-lg bg-accent px-3.5 py-2 text-sm text-white">{t.question}</p>
            <span className="mt-1 grid size-6 shrink-0 place-items-center rounded-full bg-subtle"><User className="size-3.5 text-muted" aria-hidden /></span>
          </div>
          <div className="flex gap-2">
            <span className="mt-1 grid size-6 shrink-0 place-items-center rounded-full bg-accent-soft"><Bot className="size-3.5 text-accent" aria-hidden /></span>
            <div className="min-w-0 flex-1">
              {t.error ? <p role="alert" className="text-sm text-crit">{t.error}</p> : !t.answer ? (
                <p className="flex items-center gap-2 text-sm text-muted"><Loader2 className="size-4 animate-spin" /> Gathering facts…</p>
              ) : <AnswerView a={t.answer} onAsk={ask} compact={compact} onNavigate={onNavigate} />}
            </div>
          </div>
        </div>
      ))}
      <div ref={endRef} />
    </div>
  );
}

/** Question input: Enter sends, Shift+Enter adds a line. */
export const Composer = forwardRef<HTMLTextAreaElement, { id: string }>(function Composer({ id }, ref) {
  const { ask, busy } = useAssistant();
  const [input, setInput] = useState("");
  const send = () => {
    if (busy || input.trim().length < 3) return;
    void ask(input);
    setInput("");
  };
  return (
    <form className="border-t border-border p-3" onSubmit={(e) => { e.preventDefault(); send(); }}>
      <label htmlFor={id} className="sr-only">Your question</label>
      <div className="flex items-end gap-2 rounded-lg border border-border-strong bg-surface p-1.5 focus-within:border-accent">
        <textarea ref={ref} id={id} rows={1} value={input} maxLength={500} onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(); } }}
          placeholder="e.g. Why did production fall last week?" className="max-h-32 min-h-9 flex-1 resize-none bg-transparent px-2 py-1.5 text-sm text-ink outline-none focus-visible:outline-none placeholder:text-faint" />
        <Button type="submit" variant="primary" size="icon" disabled={busy || input.trim().length < 3} aria-label="Send question">
          {busy ? <Loader2 className="animate-spin" /> : <ArrowUp />}
        </Button>
      </div>
    </form>
  );
});

export function AnswerView({ a, onAsk, compact = false, onNavigate }: { a: AssistantAnswer; onAsk: (q: string) => void; compact?: boolean; onNavigate?: () => void }) {
  return (
    <div className="space-y-3">
      <div>
        <div className="mb-1 flex flex-wrap items-center gap-2">
          <p className="text-sm font-medium text-ink">{a.title}</p>
          <Badge tone={a.mode === "llm" ? "accent" : "neutral"}>{a.mode === "llm" ? `AI-written · ${a.model}` : "Rule-based"}</Badge>
          {a.period.label && <span className="text-xs text-muted">{a.period.label}</span>}
        </div>
        <p className="text-sm leading-relaxed whitespace-pre-line text-ink-2">{a.answer}</p>
        {a.unverified_numbers.length > 0 && (
          <p className="mt-2 flex items-start gap-1.5 rounded-md bg-warn-soft px-2.5 py-1.5 text-xs text-warn">
            <AlertTriangle className="mt-0.5 size-3.5 shrink-0" aria-hidden />
            These numbers in the AI text do not appear in the verified facts: {a.unverified_numbers.join(", ")}. Rely on the facts below.
          </p>
        )}
        {a.llm_error && a.mode === "rule_based" && <p className="mt-1 text-[11px] text-faint">LLM unavailable: {a.llm_error}</p>}
      </div>
      {a.facts.length > 0 && (
        <div className="rounded-md border border-border">
          <p className="flex items-center gap-1.5 border-b border-border bg-subtle/60 px-3 py-1.5 text-[11px] font-semibold tracking-wide text-muted uppercase"><Database className="size-3" aria-hidden /> Verified facts</p>
          <dl className="divide-y divide-border">
            {a.facts.map((f, i) => (
              <div key={i} className={cn("grid gap-1 px-3 py-1.5 text-xs", !compact && "sm:grid-cols-[minmax(140px,220px)_1fr_auto] sm:gap-3")}>
                <dt className="text-muted">{f.label}</dt>
                <dd className="tabular text-ink">{f.value}</dd>
                <dd className="text-[11px] text-faint">{f.source}</dd>
              </div>
            ))}
          </dl>
        </div>
      )}
      {a.recommendations.length > 0 && (
        <div>
          <p className="mb-1 text-[11px] font-semibold tracking-wide text-muted uppercase">Suggested next steps</p>
          <ul className="list-disc space-y-1 pl-5 text-[13px] text-ink-2">{a.recommendations.map((r) => <li key={r}>{r}</li>)}</ul>
        </div>
      )}
      {a.links.length > 0 && (
        <div className="flex flex-wrap gap-2">
          {a.links.map((l) => <Link key={l.href} href={l.href} onClick={onNavigate} className="text-xs font-medium text-accent hover:underline">{l.label} →</Link>)}
        </div>
      )}
      {a.suggestions.length > 0 && (
        <div className="flex flex-wrap gap-1.5">{a.suggestions.slice(0, 3).map((s) => <button key={s} type="button" onClick={() => onAsk(s)} className="rounded-full border border-border px-2.5 py-1 text-left text-xs text-ink-2 hover:bg-subtle">{s}</button>)}</div>
      )}
    </div>
  );
}
