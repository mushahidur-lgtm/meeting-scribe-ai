import { cn } from "@/lib/utils";
import type { Status } from "@/lib/types";

const LABEL: Record<Status, string> = {
  uploaded: "Uploaded", queued: "Queued", extracting: "Extracting audio", transcribing: "Transcribing",
  transcribed: "Transcribed", summarizing: "Summarising", completed: "Ready", failed: "Failed",
};
const TONE: Record<Status, string> = {
  uploaded: "bg-rule/60 text-ink", queued: "bg-rule/60 text-ink", extracting: "bg-marker-wash text-ink",
  transcribing: "bg-marker-wash text-ink", transcribed: "bg-signal-wash text-ink", summarizing: "bg-marker-wash text-ink",
  completed: "bg-signal text-signal-ink", failed: "bg-danger-wash text-danger",
};
export const isActive = (s: Status) => ["queued", "extracting", "transcribing", "summarizing"].includes(s);

export function StatusBadge({ status }: { status: Status }) {
  return (
    <span data-testid="status-badge" data-status={status}
      className={cn("inline-flex items-center rounded-full px-2.5 py-0.5 text-[13px] font-medium", TONE[status])}>
      {LABEL[status]}
    </span>
  );
}

/** Waveform ribbon: bars fill left→right with progress; the leading bars pulse while work is active. */
export function WaveRibbon({ progress, active, label }: { progress: number; active: boolean; label: string }) {
  const bars = 48;
  const filled = Math.round(progress * bars);
  return (
    <div role="progressbar" aria-label={label} aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(progress * 100)}
      className="flex h-10 items-center gap-[3px]">
      {Array.from({ length: bars }, (_, i) => {
        const h = 30 + ((i * 37) % 70);
        const on = i < filled;
        return (
          <span key={i} className={cn("w-full rounded-full origin-center", on ? "bg-signal" : "bg-rule")}
            style={{ height: `${h}%`, animation: active && i >= filled - 3 && i < filled + 3 ? `wave 1.1s ease-in-out ${(i % 6) * 0.1}s infinite` : undefined }} />
        );
      })}
    </div>
  );
}
