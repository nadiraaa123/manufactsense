"use client";

import { RefreshCw, RotateCcw } from "lucide-react";
import { useEffect } from "react";

import { PageHeader } from "@/components/shared/page-header";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { api } from "@/lib/api";

import { useAssistant } from "./assistant-context";
import { ChatThread, Composer } from "./chat";

export function AssistantPage() {
  const { status, useLlm, setUseLlm, activate, turns, clear, busy } = useAssistant();
  const llmAvailable = !!status.data?.available;
  useEffect(() => { activate(); }, [activate]);

  return (
    <div>
      <PageHeader title="AI operations assistant" description="Ask about failure risk, output, quality, energy and downtime. Answers are built from controlled analytics queries — the assistant cannot run arbitrary database queries. The same conversation is available from the assistant button on every page." />
      <div className="grid gap-4 xl:grid-cols-[1fr_300px]">
        <Card className="flex h-[calc(100dvh-14rem)] min-h-[480px] flex-col overflow-hidden">
          {turns.length > 0 && (
            <div className="flex justify-end border-b border-border px-3 py-1.5">
              <Button size="sm" variant="ghost" onClick={clear} disabled={busy}><RotateCcw /> Clear conversation</Button>
            </div>
          )}
          <ChatThread />
          <Composer id="question" />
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
