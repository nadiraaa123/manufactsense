import type { Metadata } from "next";
import { Suspense } from "react";

import { Logo } from "@/components/layout/sidebar";
import { LoginForm } from "@/features/auth/login-form";

export const metadata: Metadata = { title: "Sign in" };

export default function LoginPage() {
  return (
    <div className="grid min-h-screen lg:grid-cols-[1fr_minmax(460px,0.9fr)]">
      <section className="hidden flex-col justify-between border-r border-border bg-surface p-10 lg:flex">
        <Logo />
        <div className="max-w-lg">
          <p className="text-xs font-semibold tracking-[0.08em] text-accent uppercase">Manufacturing intelligence</p>
          <h2 className="mt-3 text-3xl leading-tight font-semibold tracking-tight text-ink">
            Production, quality, energy and maintenance risk — in one place, grounded in your data.
          </h2>
          <dl className="mt-8 grid grid-cols-2 gap-x-8 gap-y-5 text-sm">
            {[
              ["OEE & losses", "Availability × Performance × Quality from shift records"],
              ["Failure risk", "Classifier trained and evaluated on AI4I 2020"],
              ["Anomaly detection", "Isolation Forest against each machine's own baseline"],
              ["Operations assistant", "Answers from verified metrics; local LLM optional"],
            ].map(([t, d]) => (
              <div key={t}>
                <dt className="font-medium text-ink">{t}</dt>
                <dd className="mt-0.5 text-muted">{d}</dd>
              </div>
            ))}
          </dl>
        </div>
        <p className="text-xs text-faint">Demo environment. Operational records are synthetic; no physical machines are connected.</p>
      </section>
      <section className="flex items-center justify-center px-5 py-12">
        <div className="w-full max-w-sm">
          <div className="mb-8 lg:hidden"><Logo /></div>
          <Suspense fallback={<div className="h-96" />}>
            <LoginForm />
          </Suspense>
        </div>
      </section>
    </div>
  );
}
