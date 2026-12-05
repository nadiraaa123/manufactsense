"use client";

import { Bot, Maximize2, RotateCcw, X } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useRef } from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

import { useAssistant } from "./assistant-context";
import { ChatThread, Composer } from "./chat";

const PANEL_ID = "assistant-panel";
const isSmallScreen = () => typeof window !== "undefined" && window.matchMedia("(max-width: 639px)").matches;

/**
 * Floating assistant: a launcher button fixed bottom-right that toggles a non-modal chat panel.
 * The page behind stays usable (you can read the dashboard while asking about it). On phones the
 * panel takes the full screen. Hidden on /assistant, which shows the same conversation full-size.
 */
export function AssistantLauncher() {
  const pathname = usePathname();
  const { panelOpen, setPanelOpen, turns, clear, busy, status } = useAssistant();
  const launcherRef = useRef<HTMLButtonElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);
  const wasOpen = useRef(false);

  useEffect(() => {
    if (panelOpen) inputRef.current?.focus();
    else if (wasOpen.current) launcherRef.current?.focus();
    wasOpen.current = panelOpen;
  }, [panelOpen]);

  if (pathname.startsWith("/assistant")) return null;

  const close = () => setPanelOpen(false);
  const llm = status.data?.available;

  return (
    <>
      {panelOpen && (
        <section
          id={PANEL_ID}
          role="dialog"
          aria-modal="false"
          aria-labelledby="assistant-panel-title"
          onKeyDown={(e) => { if (e.key === "Escape") { e.stopPropagation(); close(); } }}
          className={cn(
            "fixed z-50 flex flex-col overflow-hidden bg-surface shadow-pop",
            "inset-0",
            "sm:inset-auto sm:right-5 sm:bottom-20 sm:h-[min(640px,calc(100dvh-7rem))] sm:w-[420px] sm:rounded-lg sm:border sm:border-border",
          )}
        >
          <header className="flex items-center gap-2 border-b border-border px-3 py-2.5">
            <span className="grid size-7 shrink-0 place-items-center rounded-full bg-accent-soft"><Bot className="size-4 text-accent" aria-hidden /></span>
            <div className="min-w-0 flex-1">
              <h2 id="assistant-panel-title" className="truncate text-sm font-semibold text-ink">Operations assistant</h2>
              {status.data && <Badge tone={llm ? "ok" : "neutral"}>{llm ? `Ollama · ${status.data.selected_model}` : "Rule-based mode"}</Badge>}
            </div>
            {turns.length > 0 && (
              <Button variant="ghost" size="icon" onClick={clear} disabled={busy} aria-label="Clear conversation" title="Clear conversation"><RotateCcw /></Button>
            )}
            <Button variant="ghost" size="icon" asChild>
              <Link href="/assistant" onClick={close} aria-label="Open full view" title="Open full view"><Maximize2 /></Link>
            </Button>
            <Button variant="ghost" size="icon" onClick={close} aria-label="Close assistant" title="Close (Esc)"><X /></Button>
          </header>
          <p className="border-b border-border bg-subtle/60 px-3 py-1.5 text-[11px] leading-snug text-muted">
            Answers cover the whole plant. Name a machine (e.g. C-02) or a period (e.g. last week) to narrow them. Page filters are not applied.
          </p>
          <ChatThread compact onNavigate={() => { if (isSmallScreen()) close(); }} />
          <Composer id="assistant-panel-question" ref={inputRef} />
        </section>
      )}
      <button
        ref={launcherRef}
        type="button"
        onClick={() => setPanelOpen(!panelOpen)}
        aria-expanded={panelOpen}
        aria-controls={PANEL_ID}
        aria-label={panelOpen ? "Close assistant" : "Open assistant"}
        title={panelOpen ? "Close assistant" : "Ask the operations assistant"}
        className={cn(
          "fixed right-5 bottom-5 z-40 grid size-12 place-items-center rounded-full bg-accent text-white shadow-pop transition-colors hover:bg-accent-hover",
          panelOpen && "max-sm:hidden",
        )}
      >
        {panelOpen ? <X className="size-5" aria-hidden /> : <Bot className="size-5" aria-hidden />}
        {!panelOpen && busy && <span className="absolute top-0.5 right-0.5 size-2.5 rounded-full border-2 border-surface bg-warn" aria-hidden />}
      </button>
    </>
  );
}
