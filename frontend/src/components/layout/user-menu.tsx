"use client";

import * as DropdownMenu from "@radix-ui/react-dropdown-menu";
import { LogOut, Settings } from "lucide-react";
import Link from "next/link";

import { useAuth } from "@/lib/auth";

export function UserMenu() {
  const { user, logout } = useAuth();
  if (!user) return null;
  const initials = user.full_name.split(" ").map((p) => p[0]).slice(0, 2).join("").toUpperCase();
  return (
    <DropdownMenu.Root>
      <DropdownMenu.Trigger aria-label="User menu" className="flex items-center gap-2 rounded-md px-1.5 py-1 hover:bg-subtle">
        <span className="flex size-7 items-center justify-center rounded-full bg-ink text-[11px] font-semibold text-white">{initials}</span>
        <span className="hidden text-left leading-tight xl:block">
          <span className="block text-[13px] font-medium text-ink">{user.full_name}</span>
          <span className="block text-[11px] text-muted capitalize">{user.role}</span>
        </span>
      </DropdownMenu.Trigger>
      <DropdownMenu.Portal>
        <DropdownMenu.Content align="end" sideOffset={6} className="z-50 w-56 rounded-lg border border-border bg-surface p-1 shadow-[var(--shadow-pop)]">
          <div className="px-2.5 py-2">
            <p className="text-sm font-medium text-ink">{user.full_name}</p>
            <p className="truncate text-xs text-muted">{user.email}</p>
            <p className="mt-1 text-[11px] text-faint capitalize">Role: {user.role}</p>
          </div>
          <DropdownMenu.Separator className="my-1 h-px bg-border" />
          <DropdownMenu.Item asChild>
            <Link href="/settings" className="flex items-center gap-2 rounded px-2.5 py-1.5 text-sm text-ink-2 outline-none data-[highlighted]:bg-subtle">
              <Settings className="size-4" /> Settings
            </Link>
          </DropdownMenu.Item>
          <DropdownMenu.Item onSelect={logout} className="flex cursor-pointer items-center gap-2 rounded px-2.5 py-1.5 text-sm text-ink-2 outline-none data-[highlighted]:bg-subtle">
            <LogOut className="size-4" /> Sign out
          </DropdownMenu.Item>
        </DropdownMenu.Content>
      </DropdownMenu.Portal>
    </DropdownMenu.Root>
  );
}
