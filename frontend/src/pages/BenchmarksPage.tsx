import { Gauge, Loader2, Play } from "lucide-react";
import { useState } from "react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { EmptyState, ErrorBanner, Loading, Metric, PageHeader } from "../components/ui";
import { useToast } from "../components/Toast";
import { useAsync } from "../hooks/useAsync";
import { ApiError, api } from "../services/api";
import { dateTime, ms, num } from "../services/format";
import type { BenchmarkReport } from "../types";

const SIZES = [100, 1000, 5000, 20000];
const CONCURRENCY = [1, 2, 4, 8, 16];

export function BenchmarksPage() {
  const history = useAsync(() => api.benchmarkRuns(), []);
  const [size, setSize] = useState(1000);
  const [concurrency, setConcurrency] = useState(1);
  const [mode, setMode] = useState<"engine" | "pipeline">("engine");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [report, setReport] = useState<BenchmarkReport | null>(null);
  const shown = report ?? history.data?.[0] ?? null;
  const toast = useToast();

  async function run() {
    setBusy(true); setError(null);
    try { const r = await api.runBenchmark({ size, concurrency, mode }); setReport(r); history.reload(); toast.success(`Benchmark complete: ${num(r.results.throughput_per_s, 1)} conversations/s.`); }
    catch (err) { const m = err instanceof ApiError ? err.message : "Benchmark failed."; setError(m); }
    finally { setBusy(false); }
  }
  const lat = shown?.results.latency;
  const perDay = shown ? Math.round(shown.results.throughput_per_s * 86400) : 0;

  return (
    <>
      <PageHeader title="Performance Benchmarking" subtitle="Runs on this machine, now. Nothing on this page is pre-recorded: every figure comes from a run you trigger or one stored from an earlier run." />
      <section className="card card-pad mb-6" aria-label="Benchmark settings">
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <div><label className="label" htmlFor="b-size">Conversations</label>
            <select id="b-size" className="input" value={size} onChange={(e) => setSize(Number(e.target.value))}>{SIZES.map((s) => <option key={s} value={s}>{s.toLocaleString()}</option>)}</select></div>
          <div><label className="label" htmlFor="b-conc">Concurrency (threads)</label>
            <select id="b-conc" className="input" value={concurrency} onChange={(e) => setConcurrency(Number(e.target.value))}>{CONCURRENCY.map((c) => <option key={c} value={c}>{c}</option>)}</select></div>
          <div><label className="label" htmlFor="b-mode">Mode</label>
            <select id="b-mode" className="input" value={mode} onChange={(e) => setMode(e.target.value as "engine" | "pipeline")}>
              <option value="engine">Engine only (in memory)</option><option value="pipeline">Pipeline (evaluate + store, temp database)</option></select></div>
          <div className="flex items-end"><button className="btn-primary w-full" onClick={run} disabled={busy}>
            {busy ? <Loader2 size={16} className="animate-spin" /> : <Play size={16} />}{busy ? "Running…" : "Run benchmark"}</button></div>
        </div>
        <p className="mt-3 text-xs text-ink-400">Uses a seeded synthetic workload (20% of conversations contain injected violations) against your active policies. Pipeline mode writes to a throw-away database, never to your history. Larger runs: <code className="mono">make benchmark-stress</code>.</p>
      </section>
      {error && <ErrorBanner message={error} />}
      {!shown ? (history.loading ? <Loading /> : <EmptyState icon={<Gauge size={32} />} title="No benchmark has been run">Choose a workload above and run it to measure latency percentiles and throughput on this machine.</EmptyState>) : (
        <div className="space-y-6">
          <section className="card card-pad" aria-label="Benchmark results">
            <div className="mb-4 flex flex-wrap items-baseline justify-between gap-2"><h2 className="font-semibold">Result: {shown.workload.mode} · {num(shown.workload.conversations)} conversations · {shown.workload.concurrency} thread(s)</h2>
              <span className="text-xs text-ink-400">{dateTime(shown.created_at ?? shown.started_at)}</span></div>
            <div className="grid grid-cols-2 gap-5 sm:grid-cols-4 lg:grid-cols-5">
              <Metric label="Processed" value={num(shown.results.processed)} /><Metric label="Total time" value={`${shown.results.total_time_s} s`} />
              <Metric label="Throughput" value={`${num(shown.results.throughput_per_s, 1)} /s`} /><Metric label="Error rate" value={`${(shown.results.error_rate * 100).toFixed(2)}%`} />
              <Metric label="Peak RSS (process)" value={`${shown.results.peak_rss_mb_after} MB`} />
              <Metric label="Average latency" value={ms(lat?.mean_ms)} /><Metric label="P50 latency" value={ms(lat?.p50_ms)} /><Metric label="P95 latency" value={ms(lat?.p95_ms)} />
              <Metric label="P99 latency" value={ms(lat?.p99_ms)} /><Metric label="Max latency" value={ms(lat?.max_ms)} />
            </div>
            <div className="mt-6 h-56" role="img" aria-label="Latency percentiles chart">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={[{ n: "Mean", v: lat?.mean_ms }, { n: "P50", v: lat?.p50_ms }, { n: "P95", v: lat?.p95_ms }, { n: "P99", v: lat?.p99_ms }, { n: "Max", v: lat?.max_ms }]}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#DDE3EA" vertical={false} /><XAxis dataKey="n" tick={{ fontSize: 12 }} /><YAxis unit=" ms" tick={{ fontSize: 11 }} /><Tooltip formatter={(v) => `${Number(v).toFixed(3)} ms`} />
                  <Bar dataKey="v" fill="#0E6B88" radius={[3, 3, 0, 0]} name="Latency" /></BarChart>
              </ResponsiveContainer>
            </div>
            <p className="mt-3 rounded bg-canvas px-3 py-2 text-sm text-ink-600">
              Context: 100,000 calls/day averages ≈ 1.16 calls/s (100,000 ÷ 86,400). At the measured {num(shown.results.throughput_per_s, 1)} conversations/s, the arithmetic would be ≈ {num(perDay)} per day <em>if</em> this workload ran continuously on this machine. That is an extrapolation, not a tested capacity claim; peak traffic, real transcript sizes and a deployed stack will differ.
            </p>
          </section>
          <div className="grid gap-6 lg:grid-cols-2">
            <section className="card card-pad" aria-label="Environment"><h2 className="mb-3 font-semibold">Environment</h2>
              <dl className="space-y-2 text-sm">{[["Python", `${shown.environment.implementation} ${shown.environment.python}`], ["Platform", shown.environment.platform], ["Architecture", shown.environment.machine], ["CPU cores", String(shown.environment.cpu_count ?? "unknown")], ["Workload seed", String(shown.workload.seed)], ["Violation rate", `${shown.workload.violation_rate * 100}%`]]
                .map(([k, v]) => <div key={k} className="flex justify-between gap-4"><dt className="text-ink-400">{k}</dt><dd className="text-right font-medium">{v}</dd></div>)}</dl></section>
            <section className="card card-pad" aria-label="Assumptions"><h2 className="mb-3 font-semibold">Workload assumptions</h2>
              <ul className="list-disc space-y-1.5 pl-5 text-sm text-ink-600">{shown.assumptions.map((a) => <li key={a}>{a}</li>)}</ul></section>
          </div>
          {history.data && history.data.length > 1 && (
            <section className="card overflow-hidden" aria-label="Previous runs"><h2 className="px-5 pt-4 font-semibold">Previous runs</h2>
              <div className="overflow-x-auto"><table className="mt-2 w-full"><thead className="border-b border-line"><tr><th className="th">When</th><th className="th">Mode</th><th className="th">Conversations</th><th className="th">Threads</th><th className="th">Throughput</th><th className="th">P95</th><th className="th">P99</th></tr></thead>
                <tbody className="divide-y divide-line">{history.data.map((r) => <tr key={r.id}><td className="td text-ink-400">{dateTime(r.created_at ?? r.started_at)}</td><td className="td">{r.workload.mode}</td><td className="td tabular-nums">{num(r.workload.conversations)}</td><td className="td">{r.workload.concurrency}</td><td className="td tabular-nums">{num(r.results.throughput_per_s, 1)}/s</td><td className="td tabular-nums">{ms(r.results.latency.p95_ms)}</td><td className="td tabular-nums">{ms(r.results.latency.p99_ms)}</td></tr>)}</tbody></table></div></section>)}
        </div>
      )}
    </>
  );
}
