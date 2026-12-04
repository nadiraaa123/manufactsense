import type { Metadata } from "next";

import { ReportsPage } from "@/features/reports/reports-page";

export const metadata: Metadata = { title: "Reports & Insights" };
export const instant = false;

export default function Page() {
  return <ReportsPage />;
}
