import type { Metadata } from "next";

import { AssistantPage } from "@/features/assistant/assistant-page";

export const metadata: Metadata = { title: "AI Operations Assistant" };
export const instant = false;

export default function Page() {
  return <AssistantPage />;
}
