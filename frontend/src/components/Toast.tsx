import { CheckCircle2, X, XCircle } from "lucide-react";
import { createContext, useCallback, useContext, useMemo, useRef, useState, type ReactNode } from "react";

type Kind = "success" | "error";
interface ToastItem { id: number; kind: Kind; text: string }
interface ToastApi { success: (text: string) => void; error: (text: string) => void }

const ToastContext = createContext<ToastApi>({ success: () => {}, error: () => {} });
export const useToast = (): ToastApi => useContext(ToastContext);

export function ToastProvider({ children }: { children: ReactNode }) {
  const [items, setItems] = useState<ToastItem[]>([]);
  const next = useRef(1);
  const dismiss = useCallback((id: number) => setItems((list) => list.filter((t) => t.id !== id)), []);
  const push = useCallback((kind: Kind, text: string) => {
    const id = next.current++;
    setItems((list) => [...list.slice(-3), { id, kind, text }]);
    setTimeout(() => dismiss(id), kind === "error" ? 8000 : 5000);
  }, [dismiss]);
  const api = useMemo<ToastApi>(() => ({ success: (t) => push("success", t), error: (t) => push("error", t) }), [push]);

  return (
    <ToastContext.Provider value={api}>
      {children}
      <div className="pointer-events-none fixed right-4 top-4 z-50 flex w-[min(92vw,380px)] flex-col gap-2">
        {items.map((t) => (
          <div key={t.id} role={t.kind === "error" ? "alert" : "status"}
            className={`pointer-events-auto flex items-start gap-3 rounded-xl border bg-white px-4 py-3 text-sm shadow-lift ${t.kind === "error" ? "border-sev-critical/40" : "border-sev-ok/40"}`}>
            {t.kind === "error" ? <XCircle size={18} className="mt-0.5 shrink-0 text-sev-critical" aria-hidden /> : <CheckCircle2 size={18} className="mt-0.5 shrink-0 text-sev-ok" aria-hidden />}
            <p className="flex-1 text-ink">{t.text}</p>
            <button aria-label="Dismiss notification" className="text-ink-300 hover:text-ink" onClick={() => dismiss(t.id)}><X size={15} /></button>
          </div>
        ))}
      </div>
    </ToastContext.Provider>
  );
}
