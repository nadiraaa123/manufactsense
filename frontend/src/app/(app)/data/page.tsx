import type { Metadata } from "next";

import { DataPage } from "@/features/data/data-page";

export const metadata: Metadata = { title: "Data Management" };
export const instant = false;

export default function Page() {
  return <DataPage />;
}
