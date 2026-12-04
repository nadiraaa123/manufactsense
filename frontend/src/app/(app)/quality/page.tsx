import type { Metadata } from "next";

import { QualityPage } from "@/features/quality/quality-page";

export const metadata: Metadata = { title: "Quality Analytics" };
export const instant = false;

export default function Page() {
  return <QualityPage />;
}
