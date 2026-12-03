"use client";
import { FileAudio, UploadCloud, X } from "lucide-react";
import * as React from "react";
import { cn } from "@/lib/utils";

export const ACCEPT = [".mp4", ".mov", ".avi", ".mkv", ".mp3", ".wav", ".m4a", ".webm"];

export function validateFile(f: File, maxMb: number): string | null {
  const ext = "." + (f.name.split(".").pop() ?? "").toLowerCase();
  if (!ACCEPT.includes(ext)) return `“${f.name}” is not a supported format. Use MP4, MOV, AVI, MKV, MP3, WAV, M4A or WebM.`;
  if (f.size === 0) return `“${f.name}” is empty.`;
  if (f.size > maxMb * 1024 * 1024) return `“${f.name}” is larger than the ${maxMb} MB limit.`;
  return null;
}

export function Dropzone({ file, onFile, error, disabled }: {
  file: File | null; onFile: (f: File | null) => void; error: string | null; disabled?: boolean;
}) {
  const [over, setOver] = React.useState(false);
  const input = React.useRef<HTMLInputElement>(null);
  const pick = (f?: File) => f && onFile(f);
  return (
    <div>
      <div
        onDragOver={(e) => { e.preventDefault(); setOver(true); }} onDragLeave={() => setOver(false)}
        onDrop={(e) => { e.preventDefault(); setOver(false); if (!disabled) pick(e.dataTransfer.files[0]); }}
        className={cn("flex flex-col items-center gap-3 rounded-xl border-2 border-dashed p-10 text-center transition-colors",
          over ? "border-signal bg-signal-wash" : "border-rule bg-surface", error && "border-danger")}>
        {file ? (
          <div className="flex items-center gap-3" data-testid="selected-file">
            <FileAudio className="size-8 text-signal" aria-hidden />
            <div className="text-left"><p className="font-medium">{file.name}</p><p className="text-sm text-soft">{(file.size / 1048576).toFixed(1)} MB</p></div>
            {!disabled && <button type="button" aria-label="Remove file" className="cursor-pointer rounded p-1 hover:bg-rule" onClick={() => { onFile(null); if (input.current) input.current.value = ""; }}><X className="size-4" /></button>}
          </div>
        ) : (
          <>
            <UploadCloud className="size-10 text-soft" aria-hidden />
            <p className="text-lg font-medium">Drag a recording here</p>
            <p className="text-sm text-soft">MP4, MOV, AVI, MKV, MP3, WAV, M4A or WebM</p>
          </>
        )}
        <input ref={input} id="file" data-testid="file-input" type="file" accept={ACCEPT.join(",")} className="sr-only" disabled={disabled}
          onChange={(e) => pick(e.target.files?.[0])} aria-describedby={error ? "file-error" : undefined} />
        <label htmlFor="file" className={cn("cursor-pointer rounded-md border border-rule bg-surface px-4 py-2 text-sm font-medium hover:bg-signal-wash focus-within:outline", disabled && "pointer-events-none opacity-50")}>
          {file ? "Choose a different file" : "Browse files"}
        </label>
      </div>
      {error && <p id="file-error" role="alert" className="mt-2 text-sm text-danger">{error}</p>}
    </div>
  );
}
