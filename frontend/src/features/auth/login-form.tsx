"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { Loader2 } from "lucide-react";
import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useState } from "react";
import { useForm } from "react-hook-form";

import { loginSchema, registerSchema, type LoginValues, type RegisterValues } from "@/features/auth/schemas";
import { Button } from "@/components/ui/button";
import { FieldError, Input, Label } from "@/components/ui/input";
import { errorMessage } from "@/lib/api";
import { useAuth } from "@/lib/auth";

const DEMO_ACCOUNTS = [
  { email: "admin@manusense.demo", role: "Admin", note: "full access" },
  { email: "analyst@manusense.demo", role: "Analyst", note: "imports, anomaly triage" },
  { email: "viewer@manusense.demo", role: "Viewer", note: "read-only" },
];
export const DEMO_PASSWORD = "ManuSense!2026";
/** Hide the demo-credentials panel on shared deployments: NEXT_PUBLIC_SHOW_DEMO_ACCOUNTS=false. */
const SHOW_DEMO_ACCOUNTS = process.env.NEXT_PUBLIC_SHOW_DEMO_ACCOUNTS !== "false";

function safeNext(next: string | null): string {
  return next && next.startsWith("/") && !next.startsWith("//") ? next : "/dashboard";
}

export function LoginForm() {
  const { login, register: signUp, status } = useAuth();
  const router = useRouter();
  const search = useSearchParams();
  const [mode, setMode] = useState<"login" | "register">("login");
  const [serverError, setServerError] = useState<string | null>(null);
  const next = safeNext(search.get("next"));

  useEffect(() => {
    if (status === "authenticated") router.replace(next);
  }, [status, router, next]);

  const loginForm = useForm<LoginValues>({ resolver: zodResolver(loginSchema), defaultValues: { email: "", password: "" } });
  const registerForm = useForm<RegisterValues>({ resolver: zodResolver(registerSchema), defaultValues: { fullName: "", email: "", password: "" } });

  const onLogin = loginForm.handleSubmit(async (v) => {
    setServerError(null);
    try {
      await login(v.email, v.password);
      router.replace(next);
    } catch (e) {
      setServerError(errorMessage(e));
    }
  });

  const onRegister = registerForm.handleSubmit(async (v) => {
    setServerError(null);
    try {
      await signUp(v.email, v.fullName, v.password);
      router.replace(next);
    } catch (e) {
      setServerError(errorMessage(e));
    }
  });

  const le = loginForm.formState.errors;
  const re = registerForm.formState.errors;

  return (
    <div>
      <h1 className="text-xl font-semibold tracking-tight text-ink">{mode === "login" ? "Sign in" : "Create a viewer account"}</h1>
      <p className="mt-1 text-sm text-muted">
        {mode === "login" ? "Use a demo account below or your own credentials." : "New accounts are read-only viewers in the demo organization."}
      </p>

      {serverError && (
        <div role="alert" className="mt-4 rounded-md border border-crit/25 bg-crit-soft px-3 py-2 text-sm text-crit">{serverError}</div>
      )}

      {mode === "login" ? (
        <form onSubmit={onLogin} noValidate className="mt-5 space-y-4">
          <div>
            <Label htmlFor="email">Work email</Label>
            <Input id="email" type="email" autoComplete="email" aria-invalid={!!le.email} {...loginForm.register("email")} />
            <FieldError message={le.email?.message} />
          </div>
          <div>
            <Label htmlFor="password">Password</Label>
            <Input id="password" type="password" autoComplete="current-password" aria-invalid={!!le.password} {...loginForm.register("password")} />
            <FieldError message={le.password?.message} />
          </div>
          <Button type="submit" variant="primary" className="w-full" disabled={loginForm.formState.isSubmitting}>
            {loginForm.formState.isSubmitting && <Loader2 className="animate-spin" />} Sign in
          </Button>
        </form>
      ) : (
        <form onSubmit={onRegister} noValidate className="mt-5 space-y-4">
          <div>
            <Label htmlFor="fullName">Full name</Label>
            <Input id="fullName" autoComplete="name" aria-invalid={!!re.fullName} {...registerForm.register("fullName")} />
            <FieldError message={re.fullName?.message} />
          </div>
          <div>
            <Label htmlFor="reg-email">Work email</Label>
            <Input id="reg-email" type="email" autoComplete="email" aria-invalid={!!re.email} {...registerForm.register("email")} />
            <FieldError message={re.email?.message} />
          </div>
          <div>
            <Label htmlFor="reg-password">Password</Label>
            <Input id="reg-password" type="password" autoComplete="new-password" aria-invalid={!!re.password} {...registerForm.register("password")} />
            <FieldError message={re.password?.message} />
          </div>
          <Button type="submit" variant="primary" className="w-full" disabled={registerForm.formState.isSubmitting}>
            {registerForm.formState.isSubmitting && <Loader2 className="animate-spin" />} Create account
          </Button>
        </form>
      )}

      <p className="mt-4 text-center text-sm text-muted">
        {mode === "login" ? "No account? " : "Already have an account? "}
        <button type="button" className="font-medium text-accent hover:underline" onClick={() => { setServerError(null); setMode(mode === "login" ? "register" : "login"); }}>
          {mode === "login" ? "Create a viewer account" : "Sign in"}
        </button>
      </p>

      {mode === "login" && SHOW_DEMO_ACCOUNTS && (
        <div className="mt-6 rounded-lg border border-border bg-subtle/60 p-3">
          <p className="text-xs font-medium text-ink-2">Demo accounts · password <code className="rounded bg-surface px-1 py-0.5 font-mono text-[11px]">{DEMO_PASSWORD}</code></p>
          <ul className="mt-2 space-y-1">
            {DEMO_ACCOUNTS.map((a) => (
              <li key={a.email}>
                <button
                  type="button"
                  onClick={() => { loginForm.setValue("email", a.email); loginForm.setValue("password", DEMO_PASSWORD); loginForm.clearErrors(); }}
                  className="flex w-full flex-wrap items-center justify-between gap-x-3 rounded px-2 py-1 text-left text-xs hover:bg-surface"
                >
                  <span className="font-mono text-ink-2">{a.email}</span>
                  <span className="whitespace-nowrap text-muted">{a.role} · {a.note}</span>
                </button>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
