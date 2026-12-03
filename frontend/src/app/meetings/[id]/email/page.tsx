"use client";
import { ArrowLeft, CheckCircle2, Download, Send } from "lucide-react";
import Link from "next/link";
import { useParams } from "next/navigation";
import * as React from "react";
import { toast } from "sonner";
import { PageHeader } from "@/components/app-shell";
import { Button } from "@/components/ui/button";
import { Modal } from "@/components/ui/dialog";
import { ErrorState, Skeleton } from "@/components/ui/feedback";
import { Field, Input, Textarea } from "@/components/ui/field";
import { api, downloadFile } from "@/lib/api";
import { useApi } from "@/lib/hooks";
import { parseEmails } from "@/lib/utils";

interface Defaults { subject: string; body: string; delivery_configured: boolean; has_transcript: boolean; has_notes: boolean }
interface Log { id: string; recipient: string; delivery_status: string; sent_at: string; error: string | null }

export default function EmailPage() {
  const { id } = useParams<{ id: string }>();
  const { data: d, error, reload } = useApi<Defaults>(`/meetings/${id}/email/defaults`);
  const { data: logs, reload: reloadLogs } = useApi<Log[]>(`/meetings/${id}/email/logs`);
  const [to, setTo] = React.useState("");
  const [cc, setCc] = React.useState("");
  const [subject, setSubject] = React.useState("");
  const [body, setBody] = React.useState("");
  const [tr, setTr] = React.useState(true);
  const [notes, setNotes] = React.useState(true);
  const [errs, setErrs] = React.useState<{ to?: string; cc?: string; att?: string }>({});
  const [review, setReview] = React.useState(false);
  const [sending, setSending] = React.useState(false);
  const [sendErr, setSendErr] = React.useState<string | null>(null);

  React.useEffect(() => { if (d) { setSubject(d.subject); setBody(d.body); setNotes(d.has_notes); setTr(d.has_transcript); } }, [d]);

  if (error) return <ErrorState message={error} onRetry={() => reload()} />;
  if (!d) return <div className="space-y-3"><Skeleton className="h-10 w-1/3" /><Skeleton className="h-64" /></div>;

  const toP = parseEmails(to), ccP = parseEmails(cc);
  function validate(): boolean {
    const e: typeof errs = {};
    if (toP.valid.length === 0 && toP.invalid.length === 0) e.to = "Enter at least one recipient.";
    else if (toP.invalid.length) e.to = `Not a valid email address: ${toP.invalid.join(", ")}`;
    if (ccP.invalid.length) e.cc = `Not a valid email address: ${ccP.invalid.join(", ")}`;
    if (!tr && !notes) e.att = "Select at least one attachment.";
    setErrs(e);
    return Object.keys(e).length === 0 && !!subject.trim();
  }

  async function send() {
    setSending(true); setSendErr(null);
    try {
      await api(`/meetings/${id}/email`, { method: "POST", json: { to: toP.valid, cc: ccP.valid, subject, body, attach_transcript: tr, attach_notes: notes } });
      toast.success(`Email sent to ${toP.valid.length + ccP.valid.length} recipient(s)`); setReview(false); void reloadLogs(true);
    } catch (e) { setSendErr((e as Error).message); void reloadLogs(true); } finally { setSending(false); }
  }

  return (
    <>
      <Link href={`/meetings/${id}`} className="mb-4 inline-flex items-center gap-1 text-sm text-soft hover:text-ink"><ArrowLeft className="size-4" aria-hidden />Back to meeting</Link>
      <PageHeader title="Email documents" subtitle="Attach the transcript and notes as editable Word files." />
      {!d.delivery_configured && (
        <div role="status" className="mb-6 rounded-md bg-marker-wash p-3 text-sm" data-testid="smtp-warning">
          Email delivery is not set up on this server. Download the documents and send them from your own email app.
          <span className="mt-2 flex gap-2">
            <Button size="sm" variant="secondary" onClick={() => downloadFile(`/meetings/${id}/export/transcript`, "transcript.docx")}><Download className="size-4" aria-hidden />Transcript</Button>
            <Button size="sm" variant="secondary" disabled={!d.has_notes} onClick={() => downloadFile(`/meetings/${id}/export/notes`, "notes.docx")}><Download className="size-4" aria-hidden />Meeting notes</Button>
          </span>
        </div>
      )}
      <form noValidate className="grid max-w-3xl gap-5" onSubmit={(e) => { e.preventDefault(); if (validate()) setReview(true); }}>
        <Field label="To" htmlFor="to" hint="Separate addresses with commas." error={errs.to}><Input id="to" value={to} onChange={(e) => setTo(e.target.value)} aria-invalid={!!errs.to} placeholder="name@company.com" /></Field>
        <Field label="Cc" htmlFor="cc" error={errs.cc}><Input id="cc" value={cc} onChange={(e) => setCc(e.target.value)} aria-invalid={!!errs.cc} /></Field>
        <Field label="Subject" htmlFor="subject"><Input id="subject" value={subject} maxLength={300} onChange={(e) => setSubject(e.target.value.replace(/[\r\n]/g, " "))} /></Field>
        <Field label="Message" htmlFor="body"><Textarea id="body" rows={11} value={body} onChange={(e) => setBody(e.target.value)} /></Field>
        <fieldset>
          <legend className="mb-2 text-sm font-medium">Attachments</legend>
          <div className="flex flex-wrap gap-5">
            <label className="flex items-center gap-2 text-sm"><input type="checkbox" className="size-4 accent-[var(--signal)]" checked={tr} disabled={!d.has_transcript} onChange={(e) => setTr(e.target.checked)} />Transcript (.docx)</label>
            <label className="flex items-center gap-2 text-sm"><input type="checkbox" className="size-4 accent-[var(--signal)]" checked={notes} disabled={!d.has_notes} onChange={(e) => setNotes(e.target.checked)} />Meeting notes (.docx){!d.has_notes && <span className="text-soft"> — generate notes first</span>}</label>
          </div>
          {errs.att && <p role="alert" className="mt-1 text-[13px] text-danger">{errs.att}</p>}
        </fieldset>
        <div><Button type="submit" disabled={!d.delivery_configured}><Send className="size-4" aria-hidden />Review and send</Button></div>
      </form>

      {logs && logs.length > 0 && (
        <section className="mt-10 max-w-3xl"><h2 className="mb-2 text-lg font-semibold">Delivery history</h2>
          <ul className="divide-y divide-rule rounded-lg border border-rule bg-surface text-sm" data-testid="email-log">
            {logs.map((l) => (<li key={l.id} className="flex justify-between gap-3 px-4 py-2"><span>{l.recipient}</span><span className={l.delivery_status === "sent" ? "text-signal" : "text-danger"}>{l.delivery_status === "sent" ? "Sent" : `Failed${l.error ? ` — ${l.error}` : ""}`}</span></li>))}
          </ul></section>
      )}

      <Modal open={review} onOpenChange={setReview} title="Send this email?" description="Check the details before sending.">
        <dl className="mb-4 space-y-2 text-sm" data-testid="confirm-details">
          <div><dt className="text-soft">To</dt><dd>{toP.valid.join(", ")}</dd></div>
          {ccP.valid.length > 0 && <div><dt className="text-soft">Cc</dt><dd>{ccP.valid.join(", ")}</dd></div>}
          <div><dt className="text-soft">Subject</dt><dd>{subject}</dd></div>
          <div><dt className="text-soft">Attachments</dt><dd className="flex flex-col">{tr && <span className="flex items-center gap-1"><CheckCircle2 className="size-4 text-signal" aria-hidden />Transcript.docx</span>}{notes && <span className="flex items-center gap-1"><CheckCircle2 className="size-4 text-signal" aria-hidden />Meeting notes.docx</span>}</dd></div>
        </dl>
        {sendErr && <p role="alert" className="mb-3 rounded-md bg-danger-wash p-3 text-sm text-danger" data-testid="send-error">{sendErr}</p>}
        <div className="flex justify-end gap-2"><Button variant="secondary" onClick={() => setReview(false)}>Back to editing</Button><Button loading={sending} onClick={send} data-testid="confirm-send">Send email</Button></div>
      </Modal>
    </>
  );
}
