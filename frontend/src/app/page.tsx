"use client";
import { Upload } from "lucide-react";
import Link from "next/link";
import { PageHeader } from "@/components/app-shell";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/feedback";
import { MeetingBrowser } from "@/components/meeting/browser";
import { useApi } from "@/lib/hooks";
import type { Stats } from "@/lib/types";
import { fmtDuration } from "@/lib/utils";

export default function Dashboard() {
  const { data: stats } = useApi<Stats>("/stats");
  const active = stats ? (stats.by_status.queued ?? 0) + (stats.by_status.extracting ?? 0) + (stats.by_status.transcribing ?? 0) : 0;
  return (
    <>
      <PageHeader title="Dashboard" subtitle="Your meetings, transcripts and notes in one place."
        actions={<Button asChild><Link href="/upload"><Upload className="size-4" aria-hidden />Upload recording</Link></Button>} />
      <dl className="mb-8 flex flex-wrap gap-x-12 gap-y-4 border-y border-rule py-5" aria-label="Summary">
        {[
          ["Meetings processed", stats ? String(stats.total_meetings) : null, "stat-meetings"],
          ["Recorded time", stats ? fmtDuration(stats.total_duration) : null, "stat-duration"],
          ["In progress", stats ? String(active) : null, "stat-active"],
          ["Failed", stats ? String(stats.by_status.failed ?? 0) : null, "stat-failed"],
        ].map(([label, value, id]) => (
          <div key={label as string}>
            <dt className="text-sm text-soft">{label}</dt>
            <dd className="text-2xl font-semibold tabular-nums" data-testid={id as string}>{value ?? <Skeleton className="mt-1 h-7 w-16" />}</dd>
          </div>
        ))}
      </dl>
      <h2 className="mb-3 text-lg font-semibold">Recent meetings</h2>
      <MeetingBrowser limit={10} />
    </>
  );
}
