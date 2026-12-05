import { Download, FileJson, FileSpreadsheet, Loader2 } from "lucide-react";
import { useState } from "react";
import { PageHeader } from "../components/ui";
import { useToast } from "../components/Toast";
import { ApiError, downloadReport } from "../services/api";

const REPORTS = [
  { kind: "summary", title: "Evaluation summary", text: "Totals, detection rate, severity and category distributions, trend, top policies." },
  { kind: "evaluations", title: "Evaluations", text: "One row per stored evaluation: status, risk score, severity, violation count, timing." },
  { kind: "violations", title: "Violation summary", text: "One row per violation with policy, evidence, explanation and recommended action." },
  { kind: "adversarial", title: "Adversarial test results", text: "Per-scenario outcomes from the most recent adversarial run (run one first)." },
];

export function ReportsPage() {
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [done, setDone] = useState<string | null>(null);
  const toast = useToast();

  async function get(kind: string, format: "json" | "csv") {
    const key = `${kind}.${format}`;
    setBusy(key); setError(null); setDone(null);
    try { await downloadReport(kind, format); setDone(`Downloaded voiceguard-${key}`); toast.success(`Downloaded voiceguard-${key}`); }
    catch (err) { const m = err instanceof ApiError ? err.message : "Download failed."; setError(m); }
    finally { setBusy(null); }
  }
  return (
    <>
      <PageHeader title="Reports" subtitle="Generated on demand from stored data. CSV cells that start with =, +, - or @ are prefixed with an apostrophe to prevent spreadsheet formula injection." />
      {error && <div role="alert" className="mb-4 rounded-lg border border-sev-critical/30 bg-tint-critical px-4 py-3 text-sm text-sev-critical">{error}</div>}
      {done && <p className="mb-4 rounded-lg bg-tint-ok px-4 py-2.5 text-sm text-sev-ok">{done}</p>}
      <div className="grid gap-4 md:grid-cols-2">
        {REPORTS.map((r) => (
          <section key={r.kind} className="card card-pad"><div className="flex items-start gap-3"><Download size={20} className="mt-0.5 text-brand" aria-hidden />
            <div className="flex-1"><h2 className="font-semibold">{r.title}</h2><p className="mt-1 text-sm text-ink-400">{r.text}</p>
              <div className="mt-4 flex gap-2">{(["json", "csv"] as const).map((f) => (
                <button key={f} className="btn-secondary" disabled={busy !== null} onClick={() => get(r.kind, f)} aria-label={`Download ${r.title} as ${f.toUpperCase()}`}>
                  {busy === `${r.kind}.${f}` ? <Loader2 size={15} className="animate-spin" /> : f === "json" ? <FileJson size={15} /> : <FileSpreadsheet size={15} />}{f.toUpperCase()}</button>))}</div></div></div></section>
        ))}
      </div>
    </>
  );
}
