"use client";
import { FileAudio } from "lucide-react";
import * as React from "react";
import { Button } from "@/components/ui/button";
import { Field, Input } from "@/components/ui/field";
import { api } from "@/lib/api";

export default function Login() {
  const [pw, setPw] = React.useState("");
  const [err, setErr] = React.useState<string | null>(null);
  const [busy, setBusy] = React.useState(false);
  return (
    <div className="grid min-h-dvh place-items-center p-4">
      <form className="w-full max-w-sm space-y-5 rounded-xl border border-rule bg-surface p-8" onSubmit={async (e) => {
        e.preventDefault(); setBusy(true); setErr(null);
        try { await api("/auth/login", { method: "POST", json: { password: pw } }); window.location.href = "/"; }
        catch (x) { setErr((x as Error).message); } finally { setBusy(false); }
      }}>
        <div className="flex items-center gap-2 text-lg font-semibold"><FileAudio className="size-6 text-signal" aria-hidden />MeetingScribe AI</div>
        <Field label="Password" htmlFor="pw" error={err}>
          <Input id="pw" type="password" autoComplete="current-password" autoFocus value={pw} onChange={(e) => setPw(e.target.value)} aria-invalid={!!err} />
        </Field>
        <Button type="submit" className="w-full" loading={busy} disabled={!pw}>Sign in</Button>
      </form>
    </div>
  );
}
