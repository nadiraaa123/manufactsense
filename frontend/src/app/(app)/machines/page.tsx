import type { Metadata } from "next";

import { MachinesPage } from "@/features/machines/machines-page";

export const metadata: Metadata = { title: "Machine Performance" };
export const instant = false;

export default function Page() {
  return <MachinesPage />;
}
