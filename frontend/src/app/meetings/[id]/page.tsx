"use client";
import { Download, FileText, Mail, NotebookText, RefreshCw, Trash2 } from "lucide-react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import * as React from "react";
import { toast } from "sonner";
import { PageHeader } from "@/components/app-shell";
import { isActive, StatusBadge, WaveRibbon } from "@/components/status";
import { Button } from "@/components/ui/button";
import { ConfirmDialog } from "@/components/ui/dialog";
import { ErrorState, Skeleton } from "@/components/ui/feedback";
import { api, ApiError, downloadFile } from "@/lib/api";
import { useApi } from "@/lib/hooks";
import type { Meeting } from "@/lib/types";
import { fmtDuration, fmtMeetingDate } from "@/lib/utils";

export default function MeetingPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const { data: m, error, loading, reload } = useApi<Meeting>(`/meetings/${id}`, {
    refreshMs: (d) => (d && isActive(d.processing_status) ? 1500 : false),
  });
  const [confirm, setConfirm] = React.useState(false);
  const [busy, setBusy] = React.useState<string | null>(null);
  const [forceRetry, setForceRetry] = React.useState(false);

  if (error) return <ErrorState message={error} onRetry={() => reload()} />;
  if (loading || !m) return <div className="space-y-4"><Skeleton className="h-10 w-1/2" /><Skeleton className="h-24" /><Skeleton className="h-40" /></div>;

  const run = async (key: string, fn: () => Promise<unknown>, ok?: string) => {
    setBusy(key);
    try { await fn(); if (ok) toast.success(ok); } catch (e) { toast.error((e as Error).message); } finally { setBusy(null); }
  };
  const active = isActive(m.processing_status);

  return (
    <>
      <PageHeader title={m.title}
        subtitle={`${fmtMeetingDate(m)} · ${fmtDuration(m.recording_duration)} · ${m.original_filename}`}
        actions={<Button variant="danger-ghost" onClick={() => setConfirm(true)} disabled={active && m.processing_status !== "queued"}><Trash2 className="size-4" aria-hidden />Delete meeting</Button>} />
      <div className="mb-6 flex items-center gap-3"><StatusBadge status={m.processing_status} />{m.language && <span className="text-sm text-soft">Language: {m.language}</span>}</div>

      {active && (
        <section className="mb-8 rounded-lg border border-rule bg-surface p-5" aria-live="polite" data-testid="processing-panel">
          <WaveRibbon progress={m.progress} active label="Processing progress" />
          <p className="mt-2 text-sm text-soft">{m.status_detail ?? "Working…"} · {Math.round(m.progress * 100)}%. Long recordings can take a while; you can leave this page.</p>
        </section>
      )}
      {m.processing_status === "failed" && (
        <section role="alert" className="mb-8 flex flex-wrap items-center gap-3 rounded-lg border border-danger/40 bg-danger-wash p-4" data-testid="failure-panel">
          <p className="flex-1 text-sm"><strong>Processing failed.</strong> {m.status_detail}</p>
          <Button loading={busy === "retry"} onClick={() => run("retry", async () => {
            try { await api(`/meetings/${id}/transcribe`, { method: "POST" }); }
            catch (e) { if ((e as ApiError).status === 409 && /edits/.test((e as Error).message)) { setForceRetry(true); return; } throw e; }
            await reload(true);
          }, "Retrying transcription")}><RefreshCw className="size-4" aria-hidden />Retry</Button>
        </section>
      )}

      <div className="grid gap-4 md:grid-cols-3">
        {[
          { href: `transcript`, icon: FileText, title: "Transcript", body: m.has_transcript ? "Read, search and correct what was said." : "Available once transcription finishes.", ok: m.has_transcript },
          { href: `notes`, icon: NotebookText, title: "Meeting notes", body: m.has_summary ? "Edit the summary, decisions and action items." : "Generate notes from the transcript.", ok: m.has_transcript },
          { href: `email`, icon: Mail, title: "Email", body: "Send the documents to attendees.", ok: m.has_transcript },
        ].map(({ href, icon: Icon, title, body, ok }) => ok ? (
          <Link key={href} href={`/meetings/${id}/${href}`} className="rounded-lg border border-rule bg-surface p-5 transition-colors hover:bg-signal-wash">
            <Icon className="mb-3 size-5 text-signal" aria-hidden /><h2 className="font-semibold">{title}</h2><p className="text-sm text-soft">{body}</p>
          </Link>
        ) : (
          <div key={href} aria-disabled className="rounded-lg border border-rule bg-surface p-5 opacity-60">
            <Icon className="mb-3 size-5 text-soft" aria-hidden /><h2 className="font-semibold">{title}</h2><p className="text-sm text-soft">{body}</p>
          </div>
        ))}
      </div>

      <h2 className="mb-3 mt-10 text-lg font-semibold">Word documents</h2>
      <div className="flex flex-wrap gap-2">
        {([["transcript", "Transcript", m.has_transcript], ["notes", "Meeting minutes", m.has_summary], ["combined", "Minutes and transcript", m.has_transcript]] as const).map(([k, label, ok]) => (
          <Button key={k} variant="secondary" disabled={!ok} loading={busy === k} data-testid={`export-${k}`}
            onClick={() => run(k, () => downloadFile(`/meetings/${id}/export/${k}`, `${k}.docx`), `${label} downloaded`)}>
            <Download className="size-4" aria-hidden />{label} (.docx)
          </Button>
        ))}
      </div>
      {m.description && <p className="mt-8 max-w-prose text-soft">{m.description}</p>}

      <ConfirmDialog open={forceRetry} onOpenChange={setForceRetry} danger title="Replace your edited transcript?" confirmLabel="Re-transcribe"
        description="This recording has a transcript you edited. Re-transcribing replaces it with a fresh machine transcript. Your notes are kept."
        onConfirm={() => { setForceRetry(false); void run("retry", async () => { await api(`/meetings/${id}/transcribe?force=true`, { method: "POST" }); await reload(true); }, "Retrying transcription"); }} />
      <ConfirmDialog open={confirm} onOpenChange={setConfirm} danger title="Delete this meeting?" confirmLabel="Delete meeting"
        description="The recording, transcript, notes and email history will be permanently removed. This cannot be undone." loading={busy === "delete"}
        onConfirm={() => run("delete", async () => { await api(`/meetings/${id}`, { method: "DELETE" }); router.push("/meetings"); }, "Meeting deleted")} />
    </>
  );
}
