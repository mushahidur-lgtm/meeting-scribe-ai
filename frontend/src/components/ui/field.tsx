import * as React from "react";
import { cn } from "@/lib/utils";

const base = "w-full rounded-md border border-rule bg-surface px-3 text-sm text-ink placeholder:text-soft/70 disabled:opacity-60 aria-[invalid=true]:border-danger";

export const Input = React.forwardRef<HTMLInputElement, React.InputHTMLAttributes<HTMLInputElement>>(
  ({ className, ...p }, ref) => <input ref={ref} className={cn(base, "h-10", className)} {...p} />);
Input.displayName = "Input";

export const Textarea = React.forwardRef<HTMLTextAreaElement, React.TextareaHTMLAttributes<HTMLTextAreaElement>>(
  ({ className, ...p }, ref) => <textarea ref={ref} className={cn(base, "py-2 leading-relaxed", className)} {...p} />);
Textarea.displayName = "Textarea";

export const Select = React.forwardRef<HTMLSelectElement, React.SelectHTMLAttributes<HTMLSelectElement>>(
  ({ className, ...p }, ref) => <select ref={ref} className={cn(base, "h-10", className)} {...p} />);
Select.displayName = "Select";

export function Field({ label, htmlFor, hint, error, children, className }: {
  label: string; htmlFor: string; hint?: string; error?: string | null; children: React.ReactNode; className?: string;
}) {
  return (
    <div className={cn("space-y-1.5", className)}>
      <label htmlFor={htmlFor} className="text-sm font-medium">{label}</label>
      {children}
      {hint && !error && <p className="text-[13px] text-soft">{hint}</p>}
      {error && <p role="alert" className="text-[13px] text-danger">{error}</p>}
    </div>
  );
}
