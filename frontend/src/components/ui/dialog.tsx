"use client";
import * as D from "@radix-ui/react-dialog";
import { X } from "lucide-react";
import * as React from "react";
import { Button } from "./button";

export function Modal({ open, onOpenChange, title, description, children }: {
  open: boolean; onOpenChange: (o: boolean) => void; title: string; description?: string; children: React.ReactNode;
}) {
  return (
    <D.Root open={open} onOpenChange={onOpenChange}>
      <D.Portal>
        <D.Overlay className="fixed inset-0 z-50 bg-black/40" />
        <D.Content className="fixed left-1/2 top-1/2 z-50 w-[min(92vw,34rem)] max-h-[90dvh] overflow-y-auto -translate-x-1/2 -translate-y-1/2 rounded-xl border border-rule bg-surface p-6 shadow-xl">
          <D.Title className="text-lg font-semibold">{title}</D.Title>
          <D.Description className="mt-1 text-sm text-soft">{description}</D.Description>
          <div className="mt-4">{children}</div>
          <D.Close asChild><Button variant="ghost" size="icon" className="absolute right-3 top-3" aria-label="Close"><X className="size-4" /></Button></D.Close>
        </D.Content>
      </D.Portal>
    </D.Root>
  );
}

export function ConfirmDialog({ open, onOpenChange, title, description, confirmLabel, danger, loading, onConfirm }: {
  open: boolean; onOpenChange: (o: boolean) => void; title: string; description: string;
  confirmLabel: string; danger?: boolean; loading?: boolean; onConfirm: () => void;
}) {
  return (
    <Modal open={open} onOpenChange={onOpenChange} title={title} description={description}>
      <div className="flex justify-end gap-2">
        <Button variant="secondary" onClick={() => onOpenChange(false)}>Cancel</Button>
        <Button variant={danger ? "danger" : "primary"} loading={loading} onClick={onConfirm}>{confirmLabel}</Button>
      </div>
    </Modal>
  );
}
