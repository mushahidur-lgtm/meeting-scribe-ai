"use client";
import { Plus, Trash2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/field";

export function ListEditor({ label, items, onChange, emptyHint, id }: {
  label: string; items: string[]; onChange: (v: string[]) => void; emptyHint: string; id: string;
}) {
  return (
    <fieldset className="space-y-2">
      <legend className="mb-1 text-base font-semibold">{label}</legend>
      {items.length === 0 && <p className="text-sm text-soft">{emptyHint}</p>}
      <ul className="space-y-2">
        {items.map((it, i) => (
          <li key={i} className="flex gap-2">
            <Textarea aria-label={`${label} ${i + 1}`} data-testid={`${id}-item`} rows={2} value={it} className="font-serif"
              onChange={(e) => onChange(items.map((x, j) => (j === i ? e.target.value : x)))} />
            <Button variant="danger-ghost" size="icon" aria-label={`Remove ${label} ${i + 1}`} onClick={() => onChange(items.filter((_, j) => j !== i))}><Trash2 className="size-4" /></Button>
          </li>
        ))}
      </ul>
      <Button variant="secondary" size="sm" onClick={() => onChange([...items, ""])}><Plus className="size-4" aria-hidden />Add to {label.toLowerCase()}</Button>
    </fieldset>
  );
}
