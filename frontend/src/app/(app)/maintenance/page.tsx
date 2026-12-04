import type { Metadata } from "next";

import { MaintenancePage } from "@/features/maintenance/maintenance-page";

export const metadata: Metadata = { title: "Predictive Maintenance" };
export const instant = false;

export default function Page() {
  return <MaintenancePage />;
}
