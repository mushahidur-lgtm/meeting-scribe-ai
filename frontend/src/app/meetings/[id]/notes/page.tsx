"use client";
import { ArrowLeft, Download, Plus, Save, Sparkles, Trash2 } from "lucide-react";
import Link from "next/link";
import { useParams } from "next/navigation";
import * as React from "react";
import { toast } from "sonner";
import { PageHeader } from "@/components/app-shell";
import { ListEditor } from "@/components/meeting/list-editor";
import { Button } from "@/components/ui/button";
import { ConfirmDialog } from "@/components/ui/dialog";
import { EmptyState, ErrorState, Skeleton } from "@/components/ui/feedback";
import { Field, Input, Select, Textarea } from "@/components/ui/field";
import { api, ApiError, downloadFile } from "@/lib/api";
import { useApi } from "@/lib/hooks";
import type { ActionItem, Meeting, Summary } from "@/lib/types";

const FORMATS = [["detailed", "Detailed meeting minutes"], ["executive", "Executive summary"], ["brief", "Brief summary"], ["actions", "Action items only"]];
const toDateInput = (iso: string | null) => (iso ? iso.slice(0, 10) : "");

export default function NotesPage() {
  const { id } = useParams<{ id: string }>();
  const { data: meeting, reload: reloadMeeting } = useApi<Meeting>(`/meetings/${id}`);
  const [sum, setSum] = React.useState<Summary | null>(null);
  const [missing, setMissing] = React.useState(false);
  const [loadErr, setLoadErr] = React.useState<string | null>(null);
  const [loading, setLoading] = React.useState(true);
  const [fmt, setFmt] = React.useState("detailed");
  const [title, setTitle] = React.useState("");
  const [date, setDate] = React.useState("");
  const [attendees, setAttendees] = React.useState("");
  const [busy, setBusy] = React.useState<"gen" | "save" | null>(null);
  const [confirmGen, setConfirmGen] = React.useState(false);
  const [dirty, setDirty] = React.useState(false);

  React.useEffect(() => {
    api<Summary>(`/meetings/${id}/summary`).then((s) => { setSum(s); setFmt(s.format); })
      .catch((e: ApiError) => (e.status === 404 ? setMissing(true) : setLoadErr(e.message))).finally(() => setLoading(false));
  }, [id]);
  React.useEffect(() => { if (meeting) { setTitle(meeting.title); setDate(toDateInput(meeting.meeting_date)); setAttendees(meeting.attendees.join(", ")); } }, [meeting]);

  const upd = (p: Partial<Summary>) => { setSum((s) => (s ? { ...s, ...p } : s)); setDirty(true); };

  async function generate() {
    setBusy("gen"); setConfirmGen(false);
    try { const s = await api<Summary>(`/meetings/${id}/summarize`, { method: "POST", json: { format: fmt } }); setSum(s); setMissing(false); setDirty(false); toast.success("Meeting notes generated"); }
    catch (e) { toast.error((e as Error).message); } finally { setBusy(null); }
  }
  async function save() {
    if (!sum) return;
    if (!title.trim()) { toast.error("The meeting title cannot be empty."); return; }
    setBusy("save");
    try {
      await api(`/meetings/${id}`, { method: "PATCH", json: { title: title.trim(), meeting_date: date ? new Date(`${date}T12:00:00Z`).toISOString() : null, attendees: attendees.split(",").map((a) => a.trim()).filter(Boolean) } });
      setSum(await api<Summary>(`/meetings/${id}/summary`, { method: "PUT", json: sum }));
      setDirty(false); await reloadMeeting(true); toast.success("Meeting notes saved");
    } catch (e) { toast.error((e as Error).message); } finally { setBusy(null); }
  }
  const setAction = (i: number, p: Partial<ActionItem>) => upd({ action_items: sum!.action_items.map((a, j) => (j === i ? { ...a, ...p } : a)) });

  if (loadErr) return <ErrorState message={loadErr} />;
  if (loading) return <div className="space-y-3"><Skeleton className="h-10 w-1/3" /><Skeleton className="h-48" /></div>;

  const formatPicker = (
    <div className="flex flex-wrap items-center gap-2">
      <Select aria-label="Summary format" className="w-60" value={fmt} onChange={(e) => setFmt(e.target.value)}>{FORMATS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</Select>
      <Button variant={sum ? "secondary" : "primary"} loading={busy === "gen"} onClick={() => (dirty ? setConfirmGen(true) : generate())} data-testid="generate-summary">
        <Sparkles className="size-4" aria-hidden />{sum ? "Regenerate" : "Generate notes"}
      </Button>
    </div>
  );

  return (
    <>
      <Link href={`/meetings/${id}`} className="mb-4 inline-flex items-center gap-1 text-sm text-soft hover:text-ink"><ArrowLeft className="size-4" aria-hidden />{meeting?.title ?? "Meeting"}</Link>
      <PageHeader title="Meeting notes" subtitle={sum?.provider ? `Drafted by the “${sum.provider}” provider. Review before sharing.` : "Generated from the transcript."}
        actions={sum ? <>
          <Button variant="secondary" onClick={() => downloadFile(`/meetings/${id}/export/notes`, "notes.docx").catch((e) => toast.error(e.message))}><Download className="size-4" aria-hidden />.docx</Button>
          <Button onClick={save} loading={busy === "save"} disabled={!dirty} data-testid="save-notes"><Save className="size-4" aria-hidden />Save changes</Button></> : undefined} />

      {missing || !sum ? (
        <EmptyState title="No meeting notes yet" body="Choose a format and generate notes from the transcript. Names, deadlines and decisions are only included when they were actually said."
          action={formatPicker} />
      ) : (
        <div className="grid max-w-4xl gap-8">
          <div className="flex justify-end">{formatPicker}</div>
          <section className="grid gap-4 sm:grid-cols-2" aria-label="Meeting details">
            <Field label="Meeting title" htmlFor="m-title"><Input id="m-title" value={title} maxLength={200} onChange={(e) => { setTitle(e.target.value); setDirty(true); }} /></Field>
            <Field label="Date" htmlFor="m-date"><Input id="m-date" type="date" value={date} onChange={(e) => { setDate(e.target.value); setDirty(true); }} /></Field>
            <Field label="Attendees" htmlFor="m-att" hint="Separate names with commas." className="sm:col-span-2"><Input id="m-att" value={attendees} onChange={(e) => { setAttendees(e.target.value); setDirty(true); }} /></Field>
          </section>
          <Field label="Overview" htmlFor="overview"><Textarea id="overview" rows={2} className="font-serif" value={sum.overview} onChange={(e) => upd({ overview: e.target.value })} /></Field>
          <Field label="Executive summary" htmlFor="exec"><Textarea id="exec" rows={5} className="font-serif" value={sum.executive_summary} onChange={(e) => upd({ executive_summary: e.target.value })} /></Field>
          {sum.detailed_summary !== "" || sum.format === "detailed" ? <Field label="Detailed summary" htmlFor="detail"><Textarea id="detail" rows={8} className="font-serif" value={sum.detailed_summary} onChange={(e) => upd({ detailed_summary: e.target.value })} /></Field> : null}
          <ListEditor id="discussion" label="Key discussion points" items={sum.discussion_points} emptyHint="Nothing recorded." onChange={(v) => upd({ discussion_points: v })} />
          <ListEditor id="decisions" label="Decisions" items={sum.decisions} emptyHint="No decisions were stated." onChange={(v) => upd({ decisions: v })} />

          <fieldset className="space-y-2">
            <legend className="mb-1 text-base font-semibold">Action items</legend>
            {sum.action_items.length === 0 && <p className="text-sm text-soft">No action items were stated.</p>}
            <div className="space-y-3" data-testid="actions">
              {sum.action_items.map((a, i) => (
                <div key={i} className="grid gap-2 rounded-lg border border-rule bg-surface p-3 md:grid-cols-[1fr_10rem_10rem_8rem_auto]">
                  <Textarea aria-label={`Task ${i + 1}`} rows={2} className="font-serif" value={a.task} onChange={(e) => setAction(i, { task: e.target.value })} />
                  <Input aria-label={`Assignee ${i + 1}`} value={a.assignee} onChange={(e) => setAction(i, { assignee: e.target.value })} />
                  <Input aria-label={`Deadline ${i + 1}`} value={a.deadline} onChange={(e) => setAction(i, { deadline: e.target.value })} />
                  <Select aria-label={`Status ${i + 1}`} value={a.status} onChange={(e) => setAction(i, { status: e.target.value })}>{["Open", "In progress", "Done"].map((s) => <option key={s}>{s}</option>)}</Select>
                  <Button variant="danger-ghost" size="icon" aria-label={`Remove action item ${i + 1}`} onClick={() => upd({ action_items: sum.action_items.filter((_, j) => j !== i) })}><Trash2 className="size-4" /></Button>
                </div>
              ))}
            </div>
            <Button variant="secondary" size="sm" onClick={() => upd({ action_items: [...sum.action_items, { task: "", assignee: "Not specified", deadline: "Not specified", status: "Open" }] })}><Plus className="size-4" aria-hidden />Add action item</Button>
          </fieldset>

          <ListEditor id="questions" label="Outstanding questions" items={sum.open_questions} emptyHint="No open questions." onChange={(v) => upd({ open_questions: v })} />
          <ListEditor id="risks" label="Risks and blockers" items={sum.risks} emptyHint="No risks were raised." onChange={(v) => upd({ risks: v })} />
          <ListEditor id="next" label="Next steps" items={sum.next_steps} emptyHint="No next steps were stated." onChange={(v) => upd({ next_steps: v })} />
        </div>
      )}
      <ConfirmDialog open={confirmGen} onOpenChange={setConfirmGen} danger title="Replace your edits?" confirmLabel="Regenerate notes"
        description="Regenerating creates new notes from the transcript and discards the unsaved changes you made here." onConfirm={generate} />
    </>
  );
}
