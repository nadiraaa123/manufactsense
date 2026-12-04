import type { HTMLAttributes, ReactNode } from "react";

import { InfoTip } from "@/components/ui/info-tip";
import { cn } from "@/lib/utils";

export function Card({ className, ...props }: HTMLAttributes<HTMLDivElement>) {
  return <div className={cn("min-w-0 rounded-lg border border-border bg-surface shadow-[var(--shadow-card)]", className)} {...props} />;
}

interface CardHeaderProps {
  title: ReactNode;
  description?: ReactNode;
  info?: string;
  actions?: ReactNode;
  className?: string;
}

export function CardHeader({ title, description, info, actions, className }: CardHeaderProps) {
  return (
    <div className={cn("flex flex-col gap-2 px-5 pt-4 pb-2 sm:flex-row sm:items-start sm:justify-between sm:gap-3", className)}>
      <div className="min-w-0">
        <h2 className="flex items-center gap-1.5 text-sm font-semibold text-ink">
          {title}
          {info && <InfoTip text={info} />}
        </h2>
        {description && <p className="mt-0.5 text-xs text-muted">{description}</p>}
      </div>
      {actions && <div className="flex max-w-full min-w-0 items-center gap-2 overflow-x-auto sm:shrink-0">{actions}</div>}
    </div>
  );
}

export function CardBody({ className, ...props }: HTMLAttributes<HTMLDivElement>) {
  return <div className={cn("px-5 pb-5", className)} {...props} />;
}
