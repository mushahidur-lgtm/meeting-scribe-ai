"use client";
import { AlertTriangle, ArrowLeft, Copy, Download, RotateCcw, Save, Search } from "lucide-react";
import Link from "next/link";
import { useParams } from "next/navigation";
import * as React from "react";
import { toast } from "sonner";
import { PageHeader } from "@/components/app-shell";
import { Button } from "@/components/ui/button";
import { ConfirmDialog } from "@/components/ui/dialog";
import { ErrorState, Skeleton } from "@/components/ui/feedback";
import { Input, Select, Textarea } from "@/components/ui/field";
import { api, downloadFile } from "@/lib/api";
import { useApi } from "@/lib/hooks";
import type { Meeting, Segment, Transcript } from "@/lib/types";
import { cn, fmtTime } from "@/lib/utils";

const speakerName = (t: Transcript, s: string | null) => (s ? t.speakers[s] ?? s : "Speaker");

export default function TranscriptPage() {
  const { id } = useParams<{ id: string }>();
  const { data, error, loading, reload, setData } = useApi<Transcript>(`/meetings/${id}/transcript`);
  const { data: meeting } = useApi<Meeting>(`/meetings/${id}`);
  const [segs, setSegs] = React.useState<Segment[]>([]);
  const [names, setNames] = React.useState<Record<string, string>>({});
  const [dirty, setDirty] = React.useState(false);
  const [saving, setSaving] = React.useState(false);
  const [q, setQ] = React.useState("");
  const [restore, setRestore] = React.useState(false);

  React.useEffect(() => { if (data) { setSegs(data.segments); setNames(data.speakers); setDirty(false); } }, [data]);
  React.useEffect(() => {
    const warn = (e: BeforeUnloadEvent) => { if (dirty) e.preventDefault(); };
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [dirty]);

  if (error) return <ErrorState message={error} onRetry={() => reload()} />;
  if (loading || !data) return <div className="space-y-3"><Skeleton className="h-10 w-1/3" />{[0, 1, 2, 3].map((i) => <Skeleton key={i} className="h-16" />)}</div>;

  const view: Transcript = { ...data, segments: segs, speakers: names };
  const speakerKeys = Object.keys(names);
  const needle = q.trim().toLowerCase();
  const matches = needle ? segs.filter((s) => s.text.toLowerCase().includes(needle)).length : 0;
  const edit = (i: number, patch: Partial<Segment>) => { setSegs(segs.map((s, j) => (j === i ? { ...s, ...patch } : s))); setDirty(true); };
  const asText = () => segs.map((s) => `${speakerName(view, s.speaker)} — ${fmtTime(s.start)}\n${s.text}`).join("\n\n");

  async function save() {
    setSaving(true);
    try { setData(await api<Transcript>(`/meetings/${id}/transcript`, { method: "PUT", json: { segments: segs, speakers: names } })); toast.success("Transcript saved"); }
    catch (e) { toast.error((e as Error).message); } finally { setSaving(false); }
  }

  return (
    <>
      <Link href={`/meetings/${id}`} className="mb-4 inline-flex items-center gap-1 text-sm text-soft hover:text-ink"><ArrowLeft className="size-4" aria-hidden />{meeting?.title ?? "Meeting"}</Link>
      <PageHeader title="Transcript" subtitle={`${data.language ?? "Unknown language"} · model ${data.model_name ?? "unknown"}${data.edited ? " · edited" : ""}`}
        actions={<>
          <Button variant="secondary" onClick={async () => { await navigator.clipboard.writeText(asText()); toast.success("Transcript copied"); }}><Copy className="size-4" aria-hidden />Copy</Button>
          <Button variant="secondary" onClick={() => { const u = URL.createObjectURL(new Blob([asText()], { type: "text/plain" })); const a = document.createElement("a"); a.href = u; a.download = "transcript.txt"; a.click(); URL.revokeObjectURL(u); }}><Download className="size-4" aria-hidden />.txt</Button>
          <Button variant="secondary" onClick={() => downloadFile(`/meetings/${id}/export/transcript`, "transcript.docx").catch((e) => toast.error(e.message))}><Download className="size-4" aria-hidden />.docx</Button>
          <Button onClick={save} loading={saving} disabled={!dirty} data-testid="save-transcript"><Save className="size-4" aria-hidden />Save changes</Button>
        </>} />

      {data.diarization === "unavailable" && (
        <p className="mb-4 flex items-start gap-2 rounded-md bg-marker-wash p-3 text-sm" data-testid="diarization-note">
          <AlertTriangle className="mt-0.5 size-4 shrink-0" aria-hidden />Speakers were not detected automatically. Assign a speaker to each passage below, and rename speakers to their real names.
        </p>
      )}

      <div className="sticky top-0 z-10 -mx-1 mb-4 flex flex-wrap items-center gap-3 bg-paper/95 px-1 py-2 backdrop-blur">
        <div className="relative min-w-56 flex-1">
          <Search className="pointer-events-none absolute left-3 top-3 size-4 text-soft" aria-hidden />
          <Input aria-label="Search transcript" placeholder="Search within transcript" className="pl-9" value={q} onChange={(e) => setQ(e.target.value)} />
        </div>
        {needle && <span className="text-sm text-soft" role="status">{matches} {matches === 1 ? "match" : "matches"}</span>}
        <Button variant="ghost" onClick={() => setRestore(true)} disabled={!data.edited && !dirty}><RotateCcw className="size-4" aria-hidden />Restore original</Button>
      </div>

      {speakerKeys.length > 0 && (
        <fieldset className="mb-6 flex flex-wrap gap-4 rounded-lg border border-rule bg-surface p-4">
          <legend className="px-1 text-sm font-semibold">Rename speakers</legend>
          {speakerKeys.map((k) => (
            <label key={k} className="flex items-center gap-2 text-sm">
              <span className="text-soft">{k.replace("SPEAKER_", "Voice ")}</span>
              <Input value={names[k]} className="h-9 w-44" aria-label={`Name for ${k}`} maxLength={80} onChange={(e) => { setNames({ ...names, [k]: e.target.value }); setDirty(true); }} />
            </label>
          ))}
        </fieldset>
      )}

      <ol className="space-y-1" data-testid="segments">
        {segs.map((s, i) => {
          const hit = needle && s.text.toLowerCase().includes(needle);
          return (
            <li key={s.id} data-testid="segment"
              className={cn("grid gap-x-4 rounded-md border-l-4 px-3 py-2 md:grid-cols-[6.5rem_1fr]", hit ? "border-marker bg-marker-wash" : s.uncertain ? "border-marker/70" : "border-transparent")}>
              <div className="flex items-baseline gap-2 md:flex-col md:gap-0">
                <time className="font-mono text-sm tabular-nums text-soft" data-testid="timestamp">{fmtTime(s.start)}</time>
                {s.uncertain && <span className="text-[12px] font-medium text-ink"><span className="rounded bg-marker px-1.5 py-0.5 text-[#14232b]">Check wording</span></span>}
              </div>
              <div>
                <div className="mb-1 flex items-center gap-2">
                  <Select aria-label={`Speaker for passage at ${fmtTime(s.start)}`} className="h-8 w-48 text-[13px] font-semibold" value={s.speaker ?? ""}
                    onChange={(e) => edit(i, { speaker: e.target.value || null })}>
                    <option value="">No speaker</option>
                    {speakerKeys.map((k) => <option key={k} value={k}>{names[k]}</option>)}
                  </Select>
                  {s.confidence !== null && <span className="text-[12px] text-soft" title="Transcription confidence, not speaker confidence">{Math.round(s.confidence * 100)}% sure of wording</span>}
                </div>
                <Textarea aria-label={`Text at ${fmtTime(s.start)}`} value={s.text} rows={Math.max(2, Math.ceil(s.text.length / 90))}
                  className="prose-minutes max-w-none resize-none [field-sizing:content] border-transparent bg-transparent px-1 hover:border-rule focus:border-signal focus:bg-surface" onChange={(e) => edit(i, { text: e.target.value })} />
              </div>
            </li>
          );
        })}
      </ol>
      {segs.length === 0 && <p className="text-soft">No speech was detected in this recording.</p>}

      <ConfirmDialog open={restore} onOpenChange={setRestore} danger title="Restore the original transcript?" confirmLabel="Restore original"
        description="Your text edits will be replaced by the original machine transcript. Speaker names are kept."
        onConfirm={async () => { try { setData(await api<Transcript>(`/meetings/${id}/transcript/restore`, { method: "POST" })); toast.success("Original transcript restored"); } catch (e) { toast.error((e as Error).message); } setRestore(false); }} />
    </>
  );
}
