"use client";
import { ShieldAlert } from "lucide-react";
import * as React from "react";
import { toast } from "sonner";
import { PageHeader } from "@/components/app-shell";
import { Button } from "@/components/ui/button";
import { ConfirmDialog } from "@/components/ui/dialog";
import { ErrorState, Skeleton } from "@/components/ui/feedback";
import { Field, Input, Select, Textarea } from "@/components/ui/field";
import { api } from "@/lib/api";
import { useApi } from "@/lib/hooks";
import type { Prefs, SettingsView } from "@/lib/types";

const MODEL_NOTE: Record<string, string> = {
  tiny: "Fastest, lowest accuracy (~1 GB RAM)", base: "Good default on CPU (~1 GB RAM)", small: "Better accuracy (~2 GB RAM)",
  medium: "High accuracy, slow on CPU (~5 GB RAM)", "large-v3": "Best accuracy; GPU recommended (~10 GB)",
};

export default function SettingsPage() {
  const { data, error, reload } = useApi<SettingsView>("/settings");
  const [p, setP] = React.useState<Prefs | null>(null);
  const [saving, setSaving] = React.useState(false);
  const [wipe, setWipe] = React.useState(false);
  const [wiping, setWiping] = React.useState(false);
  React.useEffect(() => { if (data) setP(data.prefs); }, [data]);

  if (error) return <ErrorState message={error} onRetry={() => reload()} />;
  if (!data || !p) return <div className="space-y-3"><Skeleton className="h-10 w-1/3" /><Skeleton className="h-64" /></div>;
  const s = data.server;
  const set = <K extends keyof Prefs>(k: K, v: Prefs[K]) => setP({ ...p, [k]: v });

  return (
    <>
      <PageHeader title="Settings" subtitle="Preferences for this workspace. Secrets are configured on the server and never shown here." />
      <form className="grid max-w-3xl gap-10" onSubmit={async (e) => {
        e.preventDefault(); setSaving(true);
        try { await api("/settings", { method: "PUT", json: p }); toast.success("Settings saved"); await reload(true); } catch (x) { toast.error((x as Error).message); } finally { setSaving(false); }
      }}>
        <section className="grid gap-4"><h2 className="text-lg font-semibold">Transcription</h2>
          <Field label="Transcription model" htmlFor="wm" hint={MODEL_NOTE[p.whisper_model]}><Select id="wm" value={p.whisper_model} onChange={(e) => set("whisper_model", e.target.value)}>{data.whisper_models.map((m) => <option key={m} value={m}>{m}</option>)}</Select></Field>
          <Field label="Default language" htmlFor="lang" hint="“auto” detects the spoken language from the audio."><Select id="lang" value={p.language} onChange={(e) => set("language", e.target.value)}>{["auto", "en", "es", "fr", "de", "it", "pt", "nl", "ar", "hi", "ja", "zh"].map((l) => <option key={l}>{l}</option>)}</Select></Field>
          <p className="text-sm text-soft">Engine: {s.transcription_engine} on {s.whisper_device}. Recordings are transcribed on this server.</p>
        </section>

        <section className="grid gap-4"><h2 className="text-lg font-semibold">AI summaries</h2>
          <dl className="grid gap-1 text-sm"><div className="flex gap-2"><dt className="text-soft">Provider</dt><dd data-testid="ai-provider">{s.summary_provider}</dd></div><div className="flex gap-2"><dt className="text-soft">Model</dt><dd>{s.ai_model}</dd></div><div className="flex gap-2"><dt className="text-soft">Status</dt><dd>{s.ai_configured ? "Configured" : "Not configured"}</dd></div></dl>
          {s.external_ai && <p className="flex gap-2 rounded-md bg-marker-wash p-3 text-sm" data-testid="privacy-notice"><ShieldAlert className="mt-0.5 size-4 shrink-0" aria-hidden />Transcript text is sent to the external AI provider “{s.summary_provider}” to write summaries. Audio is never sent.</p>}
          <Field label="Default summary format" htmlFor="fmt"><Select id="fmt" value={p.summary_format} onChange={(e) => set("summary_format", e.target.value)}>{[["detailed", "Detailed meeting minutes"], ["executive", "Executive summary"], ["brief", "Brief summary"], ["actions", "Action items only"]].map(([v, l]) => <option key={v} value={v}>{l}</option>)}</Select></Field>
        </section>

        <section className="grid gap-4"><h2 className="text-lg font-semibold">Email</h2>
          <p className="text-sm" data-testid="email-status">{s.email_configured ? `Sending is configured${s.sender_email ? ` (sender ${s.sender_email})` : ""}.` : "Sending is not configured. Documents can still be downloaded."}</p>
          <Field label="Email signature" htmlFor="sig"><Textarea id="sig" rows={2} value={p.email_signature} maxLength={500} onChange={(e) => set("email_signature", e.target.value)} /></Field>
        </section>

        <section className="grid gap-4"><h2 className="text-lg font-semibold">Storage</h2>
          <Field label="Maximum upload size (MB)" htmlFor="mx" hint={`Server limit: ${s.max_upload_mb_cap} MB.`}><Input id="mx" type="number" min={1} max={s.max_upload_mb_cap} value={p.max_upload_mb} onChange={(e) => set("max_upload_mb", Number(e.target.value))} /></Field>
          <Field label="Delete recordings after (days)" htmlFor="ret" hint="0 keeps meetings until you delete them. Expired meetings are removed entirely."><Input id="ret" type="number" min={0} max={3650} value={p.retention_days} onChange={(e) => set("retention_days", Number(e.target.value))} /></Field>
        </section>
        <div><Button type="submit" loading={saving}>Save settings</Button></div>
      </form>

      <section className="mt-12 max-w-3xl rounded-lg border border-danger/40 p-5">
        <h2 className="text-lg font-semibold">Delete all data</h2>
        <p className="mb-3 text-sm text-soft">Permanently removes every meeting, recording, transcript, note and email record.</p>
        <Button variant="danger" onClick={() => setWipe(true)}>Delete all data</Button>
      </section>
      <ConfirmDialog open={wipe} onOpenChange={setWipe} danger loading={wiping} title="Delete all data?" confirmLabel="Delete everything"
        description="All meetings and recordings will be permanently deleted. This cannot be undone."
        onConfirm={async () => { setWiping(true); try { const r = await api<{ deleted: number }>("/data?confirm=DELETE", { method: "DELETE" }); toast.success(`Deleted ${r.deleted} meetings`); } catch (e) { toast.error((e as Error).message); } setWiping(false); setWipe(false); }} />
    </>
  );
}
