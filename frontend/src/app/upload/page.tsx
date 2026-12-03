"use client";
import { useRouter } from "next/navigation";
import * as React from "react";
import { toast } from "sonner";
import { PageHeader } from "@/components/app-shell";
import { Dropzone, validateFile } from "@/components/meeting/dropzone";
import { Button } from "@/components/ui/button";
import { Field, Input, Select, Textarea } from "@/components/ui/field";
import { uploadRecording } from "@/lib/api";
import { useApi } from "@/lib/hooks";
import type { SettingsView } from "@/lib/types";

const LANGS = [["auto", "Detect automatically"], ["en", "English"], ["es", "Spanish"], ["fr", "French"], ["de", "German"], ["it", "Italian"], ["pt", "Portuguese"], ["nl", "Dutch"], ["ar", "Arabic"], ["hi", "Hindi"], ["ja", "Japanese"], ["zh", "Chinese"]];

export default function UploadPage() {
  const router = useRouter();
  const { data: settings } = useApi<SettingsView>("/settings");
  const maxMb = settings?.prefs.max_upload_mb ?? 500;
  const [file, setFile] = React.useState<File | null>(null);
  const [fileErr, setFileErr] = React.useState<string | null>(null);
  const [title, setTitle] = React.useState("");
  const [titleErr, setTitleErr] = React.useState<string | null>(null);
  const [date, setDate] = React.useState("");
  const [desc, setDesc] = React.useState("");
  const [lang, setLang] = React.useState("auto");
  const [pct, setPct] = React.useState<number | null>(null);
  const [submitError, setSubmitError] = React.useState<string | null>(null);
  const abort = React.useRef<AbortController | null>(null);
  const busy = pct !== null;

  const onFile = (f: File | null) => {
    if (!f) { setFile(null); setFileErr(null); return; }
    const e = validateFile(f, maxMb);
    setFileErr(e); setFile(e ? null : f);
    if (!e && !title) setTitle(f.name.replace(/\.[^.]+$/, "").replace(/[_-]+/g, " "));
  };

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    let ok = true;
    if (!file) { setFileErr("Choose a recording to upload."); ok = false; }
    if (!title.trim()) { setTitleErr("Enter a meeting title."); ok = false; } else setTitleErr(null);
    if (!ok || !file) return;
    const form = new FormData();
    form.set("file", file); form.set("title", title.trim()); form.set("language", lang);
    if (date) form.set("meeting_date", new Date(`${date}T12:00:00Z`).toISOString());
    if (desc.trim()) form.set("description", desc.trim());
    setPct(0); setSubmitError(null);
    abort.current = new AbortController();
    try {
      const m = await uploadRecording(form, setPct, abort.current.signal);
      toast.success("Upload complete. Transcription has started.");
      router.push(`/meetings/${m.id}`);
    } catch (x) { setSubmitError((x as Error).message); setPct(null); }
  }

  return (
    <>
      <PageHeader title="Upload recording" subtitle="Audio is extracted and transcribed on this server. Nothing is sent to a transcription service." />
      <form onSubmit={submit} noValidate className="grid max-w-3xl gap-6">
        <Dropzone file={file} onFile={onFile} error={fileErr} disabled={busy} />
        <Field label="Meeting title" htmlFor="title" error={titleErr}>
          <Input id="title" value={title} maxLength={200} onChange={(e) => setTitle(e.target.value)} disabled={busy} aria-invalid={!!titleErr} />
        </Field>
        <div className="grid gap-6 sm:grid-cols-2">
          <Field label="Meeting date (optional)" htmlFor="date"><Input id="date" type="date" value={date} onChange={(e) => setDate(e.target.value)} disabled={busy} /></Field>
          <Field label="Spoken language" htmlFor="lang" hint="Detection works well for most recordings.">
            <Select id="lang" value={lang} onChange={(e) => setLang(e.target.value)} disabled={busy}>{LANGS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</Select>
          </Field>
        </div>
        <Field label="Description (optional)" htmlFor="desc"><Textarea id="desc" rows={3} value={desc} maxLength={5000} onChange={(e) => setDesc(e.target.value)} disabled={busy} /></Field>
        {busy && (
          <div role="status" aria-live="polite" data-testid="upload-progress">
            <div className="mb-1 flex justify-between text-sm"><span>Uploading…</span><span className="tabular-nums">{Math.round(pct!)}%</span></div>
            <div className="h-2 overflow-hidden rounded-full bg-rule"><div className="h-full bg-signal transition-[width]" style={{ width: `${pct}%` }} /></div>
          </div>
        )}
        {submitError && <p role="alert" className="rounded-md bg-danger-wash p-3 text-sm text-danger" data-testid="upload-error">{submitError}</p>}
        <div className="flex gap-2">
          <Button type="submit" loading={busy}>Upload and transcribe</Button>
          {busy && <Button type="button" variant="secondary" onClick={() => abort.current?.abort()}>Cancel upload</Button>}
        </div>
      </form>
    </>
  );
}
