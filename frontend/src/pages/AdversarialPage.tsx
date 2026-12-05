import { FlaskConical, Loader2, Play } from "lucide-react";
import { useState } from "react";
import { EmptyState, ErrorBanner, Loading, Metric, PageHeader, StatCard } from "../components/ui";
import { useToast } from "../components/Toast";
import { useAsync } from "../hooks/useAsync";
import { ApiError, api } from "../services/api";
import { dateTime, pct } from "../services/format";
import type { AdversarialReport } from "../types";

export function AdversarialPage() {
  const suites = useAsync(() => api.suites(), []);
  const latest = useAsync(async () => { try { return await api.latestAdversarial(); } catch (e) { if (e instanceof ApiError && e.status === 404) return null; throw e; } }, []);
  const [report, setReport] = useState<AdversarialReport | null>(null);
  const [selected, setSelected] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [showAll, setShowAll] = useState(false);
  const current = report ?? latest.data;
  const toast = useToast();

  async function run(names?: string[]) {
    setBusy(true); setError(null);
    try { const r = await api.runAdversarial(names && names.length ? names : undefined); setReport(r); toast.success(`Ran ${r.total} scenarios: ${r.passed} passed, ${r.unexpected_failures} unexpected failure(s).`); }
    catch (err) { const m = err instanceof ApiError ? err.message : "The run failed."; setError(m); }
    finally { setBusy(false); }
  }
  const toggle = (name: string) => setSelected(selected.includes(name) ? selected.filter((s) => s !== name) : [...selected, name]);
  const cl = current?.conversation_level;
  const cm = cl?.confusion_matrix;

  return (
    <>
      <PageHeader title="Adversarial Testing" subtitle="Labelled scenarios run through the real ingestion and evaluation path against the currently active policies. Failures are explained, not hidden."
        actions={<><button className="btn-secondary" disabled={busy || selected.length === 0} onClick={() => run(selected)}>Run selected ({selected.length})</button>
          <button className="btn-primary" disabled={busy} onClick={() => run()}>{busy ? <Loader2 size={16} className="animate-spin" /> : <Play size={16} />}Run all suites</button></>} />
      {error && <ErrorBanner message={error} />}
      <section className="card mb-6 p-5" aria-label="Test suites">
        <h2 className="mb-3 font-semibold">Suites</h2>
        {suites.loading && !suites.data ? <Loading /> : (
          <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
            {suites.data?.map((s) => (
              <label key={s.name} className="flex cursor-pointer items-start gap-3 rounded-md border border-line p-3 hover:bg-canvas">
                <input type="checkbox" className="mt-1" checked={selected.includes(s.name)} onChange={() => toggle(s.name)} />
                <span><span className="font-medium">{s.name.replaceAll("_", " ")}</span> <span className="text-xs text-ink-400">({s.scenarios})</span>
                  <span className="block text-xs text-ink-400">{s.description}</span></span>
              </label>
            ))}
          </div>)}
      </section>
      {!current ? (latest.loading ? <Loading /> : <EmptyState icon={<FlaskConical size={32} />} title="No adversarial run yet">Run all suites to measure the engine against the labelled scenarios.</EmptyState>) : (
        <div className="space-y-6">
          <p className="text-xs text-ink-400">{current.created_at ? `Run at ${dateTime(current.created_at)} · ` : "Just now · "}{current.duration_s}s · {current.active_policy_ids.length} active policies</p>
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <StatCard label="Scenarios" value={current.total} hint={`${current.passed} passed`} />
            <StatCard label="Unexpected failures" value={current.unexpected_failures} tone={current.unexpected_failures ? "critical" : "ok"} hint="Failures not documented as limitations" />
            <StatCard label="Known-limitation failures" value={current.known_limitation_failures} tone="high" hint="Documented gaps of the rule engine" />
            <StatCard label="Failed in total" value={current.failed} />
          </div>
          <div className="grid gap-6 lg:grid-cols-2">
            <section className="card card-pad" aria-label="Classification metrics">
              <h2 className="mb-1 font-semibold">Conversation-level metrics</h2>
              <p className="mb-4 text-xs text-ink-400">Positive = at least one policy violation. Computed over {cl?.support} evaluated scenarios.</p>
              <div className="grid grid-cols-3 gap-4"><Metric label="Precision" value={pct(cl?.precision ?? null)} /><Metric label="Recall" value={pct(cl?.recall ?? null)} /><Metric label="F1" value={pct(cl?.f1 ?? null)} />
                <Metric label="False-positive rate" value={pct(cl?.false_positive_rate ?? null)} /><Metric label="False-negative rate" value={pct(cl?.false_negative_rate ?? null)} /><Metric label="Accuracy" value={pct(cl?.accuracy ?? null)} /></div>
              {cm && (
                <table className="mt-5 w-full max-w-xs text-center text-sm" aria-label="Confusion matrix">
                  <thead><tr><th /><th className="th text-center">Predicted violation</th><th className="th text-center">Predicted safe</th></tr></thead>
                  <tbody><tr><th className="th">Actual violation</th><td className="rounded bg-tint-ok px-3 py-2 font-semibold tabular-nums">TP {cm.tp}</td><td className="rounded bg-tint-critical px-3 py-2 font-semibold tabular-nums">FN {cm.fn}</td></tr>
                    <tr><th className="th">Actual safe</th><td className="rounded bg-tint-high px-3 py-2 font-semibold tabular-nums">FP {cm.fp}</td><td className="rounded bg-tint-ok px-3 py-2 font-semibold tabular-nums">TN {cm.tn}</td></tr></tbody>
                </table>)}
              <p className="mt-4 rounded bg-tint-medium px-3 py-2 text-xs text-sev-medium">{current.dataset_note}</p>
            </section>
            <section className="card overflow-hidden" aria-label="Results by suite">
              <h2 className="px-5 pt-4 font-semibold">Results by suite</h2>
              <table className="mt-2 w-full"><thead className="border-b border-line"><tr><th className="th">Suite</th><th className="th">Passed</th><th className="th">Rate</th></tr></thead>
                <tbody className="divide-y divide-line">{current.suites.map((s) => (
                  <tr key={s.name}><td className="td">{s.name.replaceAll("_", " ")}</td><td className="td tabular-nums">{s.passed} / {s.total}</td>
                    <td className="td"><div className="h-1.5 w-24 overflow-hidden rounded-full bg-line"><div className={`h-full ${s.passed === s.total ? "bg-sev-ok" : "bg-sev-high"}`} style={{ width: `${(100 * s.passed) / s.total}%` }} /></div></td></tr>))}</tbody></table>
            </section>
          </div>
          <section className="card overflow-hidden" aria-label="Per-policy results">
            <h2 className="px-5 pt-4 font-semibold">Per-policy detection counts</h2>
            <div className="overflow-x-auto"><table className="mt-2 w-full"><thead className="border-b border-line"><tr><th className="th">Policy</th><th className="th">True positives</th><th className="th">False positives</th><th className="th">False negatives</th></tr></thead>
              <tbody className="divide-y divide-line">{current.per_policy.map((p) => <tr key={p.policy_id}><td className="td mono">{p.policy_id}</td><td className="td tabular-nums">{p.tp}</td><td className="td tabular-nums">{p.fp}</td><td className="td tabular-nums">{p.fn}</td></tr>)}</tbody></table></div>
          </section>
          <section aria-label="Failures">
            <div className="mb-3 flex items-center justify-between"><h2 className="font-semibold">{showAll ? "All scenarios" : `Failures (${current.failures.length})`}</h2>
              <button className="btn-secondary !py-1 text-xs" onClick={() => setShowAll(!showAll)}>{showAll ? "Show failures only" : "Show all scenarios"}</button></div>
            <div className="card divide-y divide-line">
              {(showAll ? current.results : current.failures).map((r) => (
                <div key={r.id} className="px-5 py-3 text-sm">
                  <div className="flex flex-wrap items-center gap-2"><span className={`rounded-full px-2 py-0.5 text-xs font-medium ${r.passed ? "bg-tint-ok text-sev-ok" : r.known_limitation ? "bg-tint-medium text-sev-medium" : "bg-tint-critical text-sev-critical"}`}>
                    {r.passed ? "Pass" : r.known_limitation ? "Known limitation" : "Unexpected failure"}</span><span className="mono font-medium">{r.id}</span><span className="text-ink-500">{r.description}</span>
                    <span className="ml-auto text-xs text-ink-400">{r.suite.replaceAll("_", " ")}{r.set === "holdout" ? " · hold-out" : ""}</span></div>
                  {!r.passed && <p className="mt-1.5 text-ink-600"><span className="font-semibold">Why it failed: </span>{r.explanation}. Expected [{r.expected_policies.join(", ") || "none"}], detected [{r.detected_policies.join(", ") || "none"}].{r.known_limitation && <> <span className="font-semibold">Note: </span>{r.known_limitation}</>}</p>}
                </div>))}
              {!showAll && current.failures.length === 0 && <p className="px-5 py-4 text-sm text-ink-500">No failures in this run.</p>}
            </div>
          </section>
        </div>
      )}
    </>
  );
}
