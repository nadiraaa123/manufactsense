"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { Loader2 } from "lucide-react";
import { useEffect } from "react";
import { useForm } from "react-hook-form";
import { toast } from "sonner";

import { DataNote, PageHeader } from "@/components/shared/page-header";
import { ErrorState, PageSkeleton } from "@/components/shared/states";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { FieldError, Input, Label } from "@/components/ui/input";
import { Table, TBody, Td, Th, THead, Tr } from "@/components/ui/table";
import { tariffSchema, type TariffValues } from "@/features/settings/schemas";
import { useApi } from "@/hooks/use-api";
import { api, errorMessage } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { titleCase } from "@/lib/format";
import type { AssistantStatus, Role } from "@/types/api";

interface AppSettings {
  facility: { id: number; name: string; electricity_price_per_kwh: number; currency: string } | null;
  assistant: { ollama_base_url: string; configured_model: string | null };
  environment: string; can_edit: boolean;
}
interface UserRow { id: number; email: string; full_name: string; role: Role; is_active: boolean }

const ROLE_INFO: Record<Role, string> = {
  admin: "Everything, including settings, users' list and model re-scoring.",
  analyst: "View all analytics, import data, triage anomalies.",
  viewer: "Read-only access to dashboards, reports and exports.",
};

export function SettingsPage() {
  const { user, can } = useAuth();
  const settings = useApi<AppSettings>("/settings");
  const users = useApi<{ rows: UserRow[] }>(can("admin") ? "/settings/users" : null);
  const assistant = useApi<AssistantStatus>("/assistant/status");

  if (settings.error) return <ErrorState message={settings.error} onRetry={settings.reload} />;
  if (!settings.data) return <PageSkeleton />;
  const s = settings.data;

  return (
    <div>
      <PageHeader title="Settings" description="Facility configuration, users and integrations." />
      <div className="grid gap-4 xl:grid-cols-2">
        {s.facility && <TariffCard facility={s.facility} canEdit={s.can_edit} onSaved={settings.reload} />}
        <Card>
          <CardHeader title="Your account" />
          <CardBody className="space-y-2 text-[13px]">
            <p><span className="text-muted">Name:</span> <span className="text-ink">{user?.full_name}</span></p>
            <p><span className="text-muted">Email:</span> <span className="text-ink">{user?.email}</span></p>
            <p className="flex items-center gap-2"><span className="text-muted">Role:</span> <Badge tone="accent">{titleCase(user?.role)}</Badge></p>
            {user && <p className="text-xs text-muted">{ROLE_INFO[user.role]}</p>}
          </CardBody>
        </Card>
        <Card>
          <CardHeader title="AI assistant (Ollama)" description="Local, free language model — optional" />
          <CardBody className="space-y-2 text-[13px]">
            <p><span className="text-muted">Server:</span> <code className="text-xs">{s.assistant.ollama_base_url}</code></p>
            <p><span className="text-muted">Configured model:</span> {s.assistant.configured_model ?? <span className="text-ink-2">auto-detect (first installed model)</span>}</p>
            <p className="flex items-center gap-2"><span className="text-muted">Status:</span>
              {!assistant.data ? "Checking…" : assistant.data.available ? <Badge tone="ok">Connected · {assistant.data.selected_model}</Badge> : <Badge tone="neutral">Not reachable — rule-based answers</Badge>}
            </p>
            <p className="text-xs text-muted">Configured through backend environment variables <code>OLLAMA_BASE_URL</code> and <code>OLLAMA_MODEL</code> (see <code>backend/.env.example</code>). Changing them requires restarting the API.</p>
          </CardBody>
        </Card>
        <Card>
          <CardHeader title="Environment" />
          <CardBody className="space-y-2 text-[13px] text-ink-2">
            <p><span className="text-muted">Mode:</span> {s.environment}</p>
            <p>All operational data in this installation is synthetic demo data generated with a fixed seed. ManuSense does not connect to machines, PLCs or meters.</p>
          </CardBody>
        </Card>
      </div>

      {can("admin") && (
        <Card className="mt-4">
          <CardHeader title="Users" description="Organisation members. New self-registered accounts receive the viewer role." />
          {users.error ? <CardBody><ErrorState message={users.error} onRetry={users.reload} /></CardBody> : !users.data ? <CardBody><p className="text-sm text-muted">Loading…</p></CardBody> : (
            <Table>
              <THead><Tr><Th>Name</Th><Th>Email</Th><Th>Role</Th><Th>Status</Th></Tr></THead>
              <TBody>{users.data.rows.map((u) => (
                <Tr key={u.id}><Td className="font-medium text-ink">{u.full_name}</Td><Td className="text-xs">{u.email}</Td><Td><Badge tone={u.role === "admin" ? "accent" : "neutral"}>{titleCase(u.role)}</Badge></Td>
                  <Td>{u.is_active ? <Badge tone="ok">Active</Badge> : <Badge tone="neutral">Disabled</Badge>}</Td></Tr>
              ))}</TBody>
            </Table>
          )}
        </Card>
      )}
      <DataNote>Secrets (JWT key, database password) live only in the backend <code>.env</code> file and are never sent to the browser.</DataNote>
    </div>
  );
}

function TariffCard({ facility, canEdit, onSaved }: { facility: NonNullable<AppSettings["facility"]>; canEdit: boolean; onSaved: () => void }) {
  const form = useForm<TariffValues>({ resolver: zodResolver(tariffSchema), defaultValues: { electricity_price_per_kwh: facility.electricity_price_per_kwh, currency: facility.currency } });
  const { register, handleSubmit, reset, formState: { errors, isSubmitting, isDirty } } = form;
  useEffect(() => { reset({ electricity_price_per_kwh: facility.electricity_price_per_kwh, currency: facility.currency }); }, [facility, reset]);

  const onSubmit = handleSubmit(async (v) => {
    try {
      await api.put("/settings/facility", v);
      toast.success("Tariff saved — energy costs now use the new rate");
      onSaved();
    } catch (e) {
      toast.error(errorMessage(e));
    }
  });

  return (
    <Card>
      <CardHeader title="Electricity tariff" description={facility.name} info="Flat rate applied to all estimated kWh when computing energy cost. Demand charges and time-of-use pricing are not modelled." />
      <CardBody>
        <form onSubmit={onSubmit} noValidate className="grid gap-4 sm:grid-cols-[1fr_120px_auto] sm:items-start">
          <div>
            <Label htmlFor="price">Price per kWh</Label>
            <Input id="price" type="number" step="0.0001" inputMode="decimal" disabled={!canEdit} aria-invalid={!!errors.electricity_price_per_kwh} {...register("electricity_price_per_kwh", { valueAsNumber: true })} />
            <FieldError message={errors.electricity_price_per_kwh?.message} />
          </div>
          <div>
            <Label htmlFor="currency">Currency</Label>
            <Input id="currency" maxLength={3} disabled={!canEdit} className="uppercase" aria-invalid={!!errors.currency} {...register("currency", { setValueAs: (v: string) => v.toUpperCase().trim() })} />
            <FieldError message={errors.currency?.message} />
          </div>
          {canEdit && <Button type="submit" variant="primary" className="sm:mt-6" disabled={isSubmitting || !isDirty}>{isSubmitting && <Loader2 className="animate-spin" />}Save</Button>}
        </form>
        {!canEdit && <p className="mt-3 text-xs text-muted">Only admins can change the tariff.</p>}
      </CardBody>
    </Card>
  );
}
