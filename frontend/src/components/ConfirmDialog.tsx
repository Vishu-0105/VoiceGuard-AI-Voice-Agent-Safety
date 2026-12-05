import { AlertTriangle } from "lucide-react";
import { useEffect, useRef, type ReactNode } from "react";

export function ConfirmDialog({ title, children, confirmLabel, danger = false, busy = false, onConfirm, onCancel }: {
  title: string; children: ReactNode; confirmLabel: string; danger?: boolean; busy?: boolean; onConfirm: () => void; onCancel: () => void;
}) {
  const cancel = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    cancel.current?.focus();
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") onCancel(); };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onCancel]);
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-ink/45 p-4" role="alertdialog" aria-modal="true" aria-labelledby="confirm-title">
      <div className="card w-full max-w-md p-6 shadow-lift">
        <div className="flex items-start gap-3">
          <div className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-full ${danger ? "bg-tint-critical text-sev-critical" : "bg-peach text-brand"}`}><AlertTriangle size={20} aria-hidden /></div>
          <div><h2 id="confirm-title" className="text-lg font-semibold">{title}</h2><div className="mt-1 text-sm text-ink-400">{children}</div></div>
        </div>
        <div className="mt-6 flex justify-end gap-2">
          <button ref={cancel} className="btn-secondary" onClick={onCancel} disabled={busy}>Cancel</button>
          <button className={danger ? "btn bg-sev-critical text-white hover:bg-[#8F1B12]" : "btn-primary"} onClick={onConfirm} disabled={busy}>{confirmLabel}</button>
        </div>
      </div>
    </div>
  );
}
