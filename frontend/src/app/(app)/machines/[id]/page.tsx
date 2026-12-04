import type { Metadata } from "next";

import { MachineDetailPage } from "@/features/machines/machine-detail-page";

export const metadata: Metadata = { title: "Machine detail" };
export const instant = false;

export default function Page() {
  return <MachineDetailPage />;
}
