"use client";
import { FileText, NotebookText } from "lucide-react";
import Link from "next/link";
import type { Meeting } from "@/lib/types";
import { fmtDuration, fmtMeetingDate } from "@/lib/utils";
import { StatusBadge } from "@/components/status";

/** Ledger rows rather than cards: dense, scannable, one row per meeting. */
export function Ledger({ items }: { items: Meeting[] }) {
  return (
    <ul className="divide-y divide-rule overflow-hidden rounded-lg border border-rule bg-surface" data-testid="meeting-list">
      {items.map((m) => (
        <li key={m.id}>
          <Link href={`/meetings/${m.id}`} data-testid="meeting-row"
            className="grid items-center gap-x-4 gap-y-1 px-4 py-3.5 transition-colors hover:bg-signal-wash md:grid-cols-[1fr_8rem_6rem_9rem_5rem]">
            <span className="min-w-0">
              <span className="block truncate font-medium">{m.title}</span>
              <span className="block truncate text-[13px] text-soft">{m.original_filename}</span>
            </span>
            <span className="text-sm text-soft">{fmtMeetingDate(m)}</span>
            <span className="text-sm text-soft">{fmtDuration(m.recording_duration)}</span>
            <span><StatusBadge status={m.processing_status} /></span>
            <span className="flex gap-2 text-soft" aria-label={`Transcript ${m.has_transcript ? "available" : "not available"}, summary ${m.has_summary ? "available" : "not available"}`}>
              <FileText className={`size-4 ${m.has_transcript ? "text-signal" : "opacity-30"}`} aria-hidden />
              <NotebookText className={`size-4 ${m.has_summary ? "text-signal" : "opacity-30"}`} aria-hidden />
            </span>
          </Link>
        </li>
      ))}
    </ul>
  );
}

export function LedgerSkeleton() {
  return <div className="space-y-px" data-testid="ledger-skeleton">{[0, 1, 2, 3].map((i) => <div key={i} className="h-16 animate-pulse rounded bg-rule/60" />)}</div>;
}
