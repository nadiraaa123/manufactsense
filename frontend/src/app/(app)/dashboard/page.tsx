import type { Metadata } from "next";

import { DashboardPage } from "@/features/dashboard/dashboard-page";

export const metadata: Metadata = { title: "Dashboard" };
// The authenticated shell renders only in the browser, so this segment cannot be validated as instant.
export const instant = false;

export default function Page() {
  return <DashboardPage />;
}
