"use client";

import {
  createSortedRowModel,
  rowSortingFeature,
  sortFn_alphanumeric,
  tableFeatures,
  useTable,
  type ColumnDef,
  type RowData,
  type SortingState,
} from "@tanstack/react-table";
import { ArrowDown, ArrowUp, ArrowUpDown } from "lucide-react";
import { useState, type ReactNode } from "react";

import { cn } from "@/lib/utils";

export const sortableFeatures = tableFeatures({
  rowSortingFeature,
  sortedRowModel: createSortedRowModel(),
  sortFns: { alphanumeric: sortFn_alphanumeric },
});

export type Features = typeof sortableFeatures;
export type Column<T extends RowData> = ColumnDef<Features, T, unknown> & { meta?: { align?: "right"; className?: string } };

interface Props<T extends RowData> {
  data: T[];
  columns: Column<T>[];
  initialSort?: SortingState;
  caption: string;
  empty?: ReactNode;
  onRowClick?: (row: T) => void;
  rowClassName?: (row: T) => string | undefined;
  dense?: boolean;
}

/** Sortable, accessible table built on TanStack Table v9 (client-side sorting). */
export function DataTable<T extends RowData>({ data, columns, initialSort = [], caption, empty, onRowClick, rowClassName, dense }: Props<T>) {
  const [sorting, setSorting] = useState<SortingState>(initialSort);
  const table = useTable({
    features: sortableFeatures,
    columns: columns as ColumnDef<Features, T, unknown>[],
    data,
    state: { sorting },
    onSortingChange: setSorting,
    enableSortingRemoval: false,
  });

  return (
    <div className="w-full overflow-x-auto">
      <table className="w-full border-collapse text-sm">
        <caption className="sr-only">{caption}</caption>
        <thead>
          {table.getHeaderGroups().map((group) => (
            <tr key={group.id} className="border-b border-border">
              {group.headers.map((header) => {
                const meta = (header.column.columnDef as Column<T>).meta;
                const sorted = header.column.getIsSorted();
                const canSort = header.column.getCanSort();
                return (
                  <th
                    key={header.id}
                    scope="col"
                    aria-sort={sorted === "asc" ? "ascending" : sorted === "desc" ? "descending" : undefined}
                    className={cn("bg-subtle/60 px-3 py-2 text-[11px] font-semibold tracking-wide whitespace-nowrap text-muted uppercase", meta?.align === "right" ? "text-right" : "text-left")}
                  >
                    {header.isPlaceholder ? null : canSort ? (
                      <button type="button" onClick={header.column.getToggleSortingHandler()} className={cn("inline-flex items-center gap-1 uppercase hover:text-ink", meta?.align === "right" && "flex-row-reverse")}>
                        <table.FlexRender header={header} />
                        {sorted === "asc" ? <ArrowUp className="size-3" /> : sorted === "desc" ? <ArrowDown className="size-3" /> : <ArrowUpDown className="size-3 opacity-40" />}
                      </button>
                    ) : (
                      <table.FlexRender header={header} />
                    )}
                  </th>
                );
              })}
            </tr>
          ))}
        </thead>
        <tbody>
          {table.getRowModel().rows.length === 0 ? (
            <tr><td colSpan={columns.length} className="px-3 py-8 text-center text-sm text-muted">{empty ?? "No rows."}</td></tr>
          ) : (
            table.getRowModel().rows.map((row) => (
              <tr
                key={row.id}
                onClick={onRowClick ? () => onRowClick(row.original as T) : undefined}
                onKeyDown={onRowClick ? (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); onRowClick(row.original as T); } } : undefined}
                tabIndex={onRowClick ? 0 : undefined}
                className={cn("border-b border-border last:border-0", onRowClick && "cursor-pointer hover:bg-subtle/60 focus-visible:bg-subtle focus-visible:outline-none", rowClassName?.(row.original as T))}
              >
                {row.getAllCells().map((cell) => {
                  const meta = (cell.column.columnDef as Column<T>).meta;
                  return (
                    <td key={cell.id} className={cn("px-3 align-middle text-ink-2", dense ? "py-1.5" : "py-2.5", meta?.align === "right" && "tabular text-right", meta?.className)}>
                      <table.FlexRender cell={cell} />
                    </td>
                  );
                })}
              </tr>
            ))
          )}
        </tbody>
      </table>
    </div>
  );
}
