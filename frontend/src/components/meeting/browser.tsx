"use client";
import { Search } from "lucide-react";
import * as React from "react";
import { Input, Select } from "@/components/ui/field";
import { EmptyState, ErrorState } from "@/components/ui/feedback";
import { Button } from "@/components/ui/button";
import { useApi } from "@/lib/hooks";
import type { Meeting, Status } from "@/lib/types";
import { Ledger, LedgerSkeleton } from "./ledger";
import { isActive } from "@/components/status";
import Link from "next/link";

const STATUSES: Status[] = ["queued", "extracting", "transcribing", "transcribed", "completed", "failed"];

export function MeetingBrowser({ limit }: { limit?: number }) {
  const [q, setQ] = React.useState("");
  const [dq, setDq] = React.useState("");
  const [status, setStatus] = React.useState("");
  const [from, setFrom] = React.useState("");
  const [to, setTo] = React.useState("");
  React.useEffect(() => { const t = setTimeout(() => setDq(q), 250); return () => clearTimeout(t); }, [q]);

  const params = new URLSearchParams();
  if (dq) params.set("q", dq);
  if (status) params.set("status", status);
  if (from) params.set("date_from", `${from}T00:00:00`);
  if (to) params.set("date_to", `${to}T23:59:59`);
  if (limit) params.set("limit", String(limit));
  const { data, error, loading, reload } = useApi<{ total: number; items: Meeting[] }>(`/meetings?${params}`, {
    refreshMs: (d) => (d?.items.some((m) => isActive(m.processing_status)) ? 3000 : false),
  });
  const filtered = !!(dq || status || from || to);

  return (
    <section aria-label="Meetings">
      <div className="mb-4 flex flex-wrap gap-2">
        <div className="relative min-w-56 flex-1">
          <Search className="pointer-events-none absolute left-3 top-3 size-4 text-soft" aria-hidden />
          <Input aria-label="Search meetings" placeholder="Search by title or filename" className="pl-9" value={q} onChange={(e) => setQ(e.target.value)} />
        </div>
        <Select aria-label="Filter by status" className="w-44" value={status} onChange={(e) => setStatus(e.target.value)}>
          <option value="">All statuses</option>
          {STATUSES.map((s) => <option key={s} value={s}>{s[0].toUpperCase() + s.slice(1)}</option>)}
        </Select>
        <Input aria-label="From date" type="date" className="w-40" value={from} onChange={(e) => setFrom(e.target.value)} />
        <Input aria-label="To date" type="date" className="w-40" value={to} onChange={(e) => setTo(e.target.value)} />
      </div>
      {error ? <ErrorState message={error} onRetry={() => reload()} />
        : loading && !data ? <LedgerSkeleton />
        : data && data.items.length === 0 ? (
          filtered ? <EmptyState title="No meetings match" body="Try a different search term or clear the filters." action={<Button variant="secondary" onClick={() => { setQ(""); setStatus(""); setFrom(""); setTo(""); }}>Clear filters</Button>} />
          : <EmptyState title="No meetings yet" body="Upload a recording and MeetingScribe will produce a transcript, minutes and action items." action={<Button asChild><Link href="/upload">Upload a recording</Link></Button>} />
        ) : data && <Ledger items={data.items} />}
    </section>
  );
}
