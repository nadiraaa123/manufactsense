"use client";

import { AlertTriangle, ArrowUp, Bot, Database, Loader2, RefreshCw, User } from "lucide-react";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";

import { PageHeader } from "@/components/shared/page-header";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { useApi } from "@/hooks/use-api";
import { api, errorMessage } from "@/lib/api";
import { cn } from "@/lib/utils";
import type { AssistantAnswer, AssistantStatus } from "@/types/api";

type Turn = { id: number; question: string; answer?: AssistantAnswer; error?: string };

export function AssistantPage() {
  const status = useApi<AssistantStatus>("/assistant/status");
  const [turns, setTurns] = useState<Turn[]>([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [useLlm, setUseLlm] = useState(true);
  const endRef = useRef<HTMLDivElement>(null);
  const llmAvailable = !!status.data?.available;

  useEffect(() => { endRef.current?.scrollIntoView({ behavior: "smooth", block: "end" }); }, [turns]);

  async function ask(question: string) {
    const q = question.trim();
    if (q.length < 3 || busy) return;
    const id = Date.now();
    setTurns((t) => [...t, { id, question: q }]);
    setInput("");
    setBusy(true);
    try {
      const { data } = await api.post<AssistantAnswer>("/assistant/ask", { question: q, use_llm: useLlm && llmAvailable });
      setTurns((t) => t.map((x) => (x.id === id ? { ...x, answer: data } : x)));
    } catch (e) {
      setTurns((t) => t.map((x) => (x.id === id ? { ...x, error: errorMessage(e) } : x)));
    } finally {
      setBusy(false);
    }
  }

  const suggestions = status.data?.suggestions ?? [];

  return (
    <div>
      <PageHeader title="AI operations assistant" description="Ask about failure risk, output, quality, energy and downtime. Answers are built from controlled analytics queries — the assistant cannot run arbitrary database queries." />
      <div className="grid gap-4 xl:grid-cols-[1fr_300px]">
        <Card className="flex h-[calc(100dvh-14rem)] min-h-[480px] flex-col overflow-hidden">
          <div className="min-h-0 flex-1 space-y-6 overflow-y-auto p-5" aria-live="polite">
            {turns.length === 0 && (
              <div className="py-10 text-center">
                <Bot className="mx-auto size-8 text-faint" aria-hidden />
                <p className="mt-3 text-sm font-medium text-ink">Ask a question about the plant</p>
                <p className="mt-1 text-xs text-muted">Try one of these:</p>
                <div className="mx-auto mt-4 flex max-w-2xl flex-wrap justify-center gap-2">
                  {suggestions.map((s) => <Button key={s} size="sm" onClick={() => ask(s)}>{s}</Button>)}
                </div>
              </div>
            )}
            {turns.map((t) => (
              <div key={t.id} className="space-y-3">
                <div className="flex justify-end gap-2">
                  <p className="max-w-[80%] rounded-lg bg-accent px-3.5 py-2 text-sm text-white">{t.question}</p>
                  <span className="mt-1 grid size-6 shrink-0 place-items-center rounded-full bg-subtle"><User className="size-3.5 text-muted" aria-hidden /></span>
                </div>
                <div className="flex gap-2">
                  <span className="mt-1 grid size-6 shrink-0 place-items-center rounded-full bg-accent-soft"><Bot className="size-3.5 text-accent" aria-hidden /></span>
                  <div className="min-w-0 flex-1">
                    {t.error ? <p role="alert" className="text-sm text-crit">{t.error}</p> : !t.answer ? (
                      <p className="flex items-center gap-2 text-sm text-muted"><Loader2 className="size-4 animate-spin" /> Gathering facts…</p>
                    ) : <AnswerView a={t.answer} onAsk={ask} />}
                  </div>
                </div>
              </div>
            ))}
            <div ref={endRef} />
          </div>
          <form className="border-t border-border p-3" onSubmit={(e) => { e.preventDefault(); ask(input); }}>
            <label htmlFor="question" className="sr-only">Your question</label>
            <div className="flex items-end gap-2 rounded-lg border border-border-strong bg-surface p-1.5 focus-within:border-accent">
              <textarea id="question" rows={1} value={input} maxLength={500} onChange={(e) => setInput(e.target.value)}
                onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); ask(input); } }}
                placeholder="e.g. Why did production fall last week?" className="max-h-32 min-h-9 flex-1 resize-none bg-transparent px-2 py-1.5 text-sm text-ink outline-none focus-visible:outline-none placeholder:text-faint" />
              <Button type="submit" variant="primary" size="icon" disabled={busy || input.trim().length < 3} aria-label="Send question">
                {busy ? <Loader2 className="animate-spin" /> : <ArrowUp />}
              </Button>
            </div>
          </form>
        </Card>

        <div className="space-y-4">
          <Card>
            <CardHeader title="Language model" actions={<Button size="sm" variant="ghost" aria-label="Re-check Ollama" onClick={async () => { await api.get("/assistant/status", { params: { refresh: true } }).catch(() => null); status.reload(); }}><RefreshCw /></Button>} />
            <CardBody className="space-y-2 text-[13px]">
              {!status.data ? <p className="text-muted">Checking…</p> : llmAvailable ? (
                <>
                  <Badge tone="ok">Ollama connected</Badge>
                  <p className="text-ink-2">Model: <span className="font-medium">{status.data.selected_model}</span></p>
                  <label className="flex items-center gap-2 text-xs text-ink-2"><input type="checkbox" checked={useLlm} onChange={(e) => setUseLlm(e.target.checked)} /> Use the LLM to phrase answers</label>
                </>
              ) : (
                <>
                  <Badge tone="neutral">Rule-based mode</Badge>
                  <p className="text-xs text-muted">No local Ollama server found at {status.data.base_url}. Answers are generated from templates over the same facts. Install Ollama and pull a model (e.g. <code className="rounded bg-subtle px-1">ollama pull llama3.2</code>) to enable natural-language phrasing.</p>
                </>
              )}
            </CardBody>
          </Card>
          <Card>
            <CardHeader title="How answers are built" />
            <CardBody>
              <ol className="list-decimal space-y-1.5 pl-4 text-xs text-ink-2">
                <li>Your question is matched to one of a fixed set of analytics functions.</li>
                <li>That function queries the database and returns <span className="font-medium">facts</span>, shown with their source.</li>
                <li>If Ollama is available, it may only rephrase those facts. Numbers in its text that are not in the facts are flagged.</li>
              </ol>
            </CardBody>
          </Card>
        </div>
      </div>
    </div>
  );
}

function AnswerView({ a, onAsk }: { a: AssistantAnswer; onAsk: (q: string) => void }) {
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
              <div key={i} className="grid gap-1 px-3 py-1.5 text-xs sm:grid-cols-[minmax(140px,220px)_1fr_auto] sm:gap-3">
                <dt className="text-muted">{f.label}</dt><dd className="tabular text-ink">{f.value}</dd><dd className="text-[11px] text-faint">{f.source}</dd>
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
      <div className={cn("flex flex-wrap gap-2", !a.links.length && !a.suggestions.length && "hidden")}>
        {a.links.map((l) => <Link key={l.href} href={l.href} className="text-xs font-medium text-accent hover:underline">{l.label} →</Link>)}
      </div>
      {a.suggestions.length > 0 && (
        <div className="flex flex-wrap gap-1.5">{a.suggestions.slice(0, 3).map((s) => <button key={s} type="button" onClick={() => onAsk(s)} className="rounded-full border border-border px-2.5 py-1 text-xs text-ink-2 hover:bg-subtle">{s}</button>)}</div>
      )}
    </div>
  );
}
