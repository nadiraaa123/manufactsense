import type { Metadata } from "next";

import { ProductionPage } from "@/features/production/production-page";

export const metadata: Metadata = { title: "Production Analytics" };
export const instant = false;

export default function Page() {
  return <ProductionPage />;
}
