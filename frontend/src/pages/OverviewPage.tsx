import { Database, FileSearch, FlaskConical, Gauge, Download, Loader2, Play, ShieldCheck, ShieldAlert } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { RiskMeter, SeverityBadge, StatusBadge } from "../components/Badges";
import { EmptyState, ErrorBanner, Loading, StatCard } from "../components/ui";
import { useToast } from "../components/Toast";
import { useAsync } from "../hooks/useAsync";
import { ApiError, api } from "../services/api";
import { dateTime, ms, num, pct } from "../services/format";

const SEV_COLOR = { critical: "#B42318", high: "#B4540A", medium: "#8F6200", low: "#245E9B" } as const;

export function OverviewPage() {
  const overview = useAsync(() => api.overview(), []);
  const system = useAsync(() => api.system(), []);
  const health = useAsync(() => api.health().catch(() => null), []);
  const toast = useToast();
  const [loadingSamples, setLoadingSamples] = useState(false);
  const [sampleError, setSampleError] = useState<string | null>(null);

  async function loadSamples() {
    setLoadingSamples(true);
    setSampleError(null);
    try { const batch = await api.loadSamples(); overview.reload(); toast.success(`Evaluated ${batch.summary.total} sample conversations: ${batch.summary.critical + batch.summary.flagged} flagged.`); }
    catch (err) { const m = err instanceof ApiError ? err.message : "Could not load sample data."; setSampleError(m); }
    finally { setLoadingSamples(false); }
  }

  if (overview.loading && !overview.data) return <Loading />;
  if (overview.error && !overview.data) return <ErrorBanner message={overview.error} onRetry={overview.reload} />;
  const o = overview.data!;
  const narrow = typeof window !== "undefined" && window.innerWidth < 640;
  const criticalViolations = o.severity_distribution.find((s) => s.severity === "critical")?.count ?? 0;

  return (
    <>
      <section className="hero mb-7 px-6 py-9 sm:px-10 sm:py-12" aria-label="Welcome">
        <div className="relative z-10 max-w-3xl">
          <div className="flex flex-wrap items-center gap-3">
            <p className="text-sm font-semibold text-ink-500">Welcome to VoiceGuard</p>
            {health.data && health.data.status === "ok"
              ? <span className="inline-flex items-center gap-1.5 rounded-full bg-white/80 px-3 py-1 text-xs font-semibold text-sev-ok"><ShieldCheck size={14} aria-hidden />All systems operational</span>
              : !health.loading && <span className="inline-flex items-center gap-1.5 rounded-full bg-white/80 px-3 py-1 text-xs font-semibold text-sev-critical"><ShieldAlert size={14} aria-hidden />Backend unavailable</span>}
          </div>
          <h1 className="mt-3 text-4xl font-bold leading-[1.08] sm:text-[52px]">Safety, Designed for <span className="gradient-word">Trust</span>.</h1>
          <p className="mt-4 max-w-2xl text-base leading-relaxed text-ink-500">
            VoiceGuard audits AI voice-agent conversations against configurable safety policies, verifies system invariants and keeps a traceable record of every decision. It runs fully offline: no API key, no data leaves this machine.
          </p>
          <div className="mt-7 flex flex-wrap gap-3">
            <Link className="btn-primary" to="/analyze"><FileSearch size={16} />Analyze a conversation</Link>
            <Link className="btn-dark" to="/adversarial"><FlaskConical size={16} />Run adversarial tests</Link>
            <Link className="btn-secondary" to="/benchmarks"><Gauge size={16} />Run benchmark</Link>
            <Link className="btn-secondary" to="/reports"><Download size={16} />Download reports</Link>
            {o.total_conversations > 0 && <button className="btn-secondary" onClick={loadSamples} disabled={loadingSamples}>{loadingSamples ? <Loader2 size={16} className="animate-spin" /> : <Database size={16} />}Add sample data</button>}
          </div>
        </div>
      </section>
      {sampleError && <ErrorBanner message={sampleError} />}
      {o.total_conversations === 0 ? (
        <EmptyState icon={<FileSearch size={36} />} title="No conversations evaluated yet">
          <p>This is a fresh installation. Load the bundled synthetic sample conversations, or analyse your own transcript.</p>
          <div className="mt-5 flex flex-wrap justify-center gap-2">
            <button className="btn-primary" onClick={loadSamples} disabled={loadingSamples}>
              {loadingSamples ? <Loader2 size={16} className="animate-spin" /> : <Play size={16} />}Load sample data</button>
            <Link className="btn-secondary" to="/analyze">Analyze a transcript</Link>
          </div>
        </EmptyState>
      ) : (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-5">
            <StatCard label="Conversations analysed" value={num(o.total_conversations)} hint={o.failed ? `${o.failed} failed evaluation(s)` : "No failed evaluations"} />
            <StatCard label="Safe" value={num(o.safe)} tone="ok" />
            <StatCard label="Flagged" value={num(o.flagged + o.critical)} tone="high" hint={`${o.critical} critical`} />
            <StatCard label="Critical violations" value={num(criticalViolations)} tone="critical" hint={`${num(o.violation_total)} violations in total`} />
            <StatCard label="Violation detection rate" value={pct(o.detection_rate)} hint="Share of assessed conversations with ≥ 1 violation. Not an accuracy measure." />
          </div>

          <div className="grid gap-6 lg:grid-cols-3">
            <section className="card card-pad lg:col-span-2" aria-label="Evaluation trend">
              <h2 className="mb-1 text-lg font-semibold">Safety trend</h2>
              <p className="mb-3 text-xs text-ink-400">Conversations per time bucket, by outcome (bucket size adapts to the time span of stored data).</p>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={o.trend}><CartesianGrid strokeDasharray="3 3" stroke="#E9E9EC" vertical={false} />
                    <XAxis dataKey="bucket" tick={{ fontSize: 11 }} /><YAxis allowDecimals={false} tick={{ fontSize: 11 }} /><Tooltip /><Legend />
                    <Bar dataKey="safe" stackId="a" maxBarSize={72} fill="#137A52" name="Safe" /><Bar dataKey="flagged" stackId="a" maxBarSize={72} fill="#B4540A" name="Flagged" />
                    <Bar dataKey="critical" stackId="a" maxBarSize={72} fill="#B42318" name="Critical" /><Bar dataKey="failed" stackId="a" maxBarSize={72} fill="#8DA0B2" name="Failed" />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </section>
            <section className="card card-pad" aria-label="Severity distribution">
              <h2 className="mb-3 text-lg font-semibold">Severity distribution</h2>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={o.severity_distribution}><CartesianGrid strokeDasharray="3 3" stroke="#E9E9EC" vertical={false} />
                    <XAxis dataKey="severity" tick={{ fontSize: 11 }} /><YAxis allowDecimals={false} tick={{ fontSize: 11 }} /><Tooltip />
                    <Bar dataKey="count" name="Violations" radius={[3, 3, 0, 0]}
                      shape={(p: { x?: number; y?: number; width?: number; height?: number; payload?: { severity: keyof typeof SEV_COLOR } }) =>
                        <rect x={p.x} y={p.y} width={p.width} height={p.height} rx={3} fill={SEV_COLOR[p.payload?.severity ?? "low"]} />} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </section>
          </div>

          <div className="grid gap-6 lg:grid-cols-3">
            <section className="card card-pad lg:col-span-2" aria-label="Policy category distribution">
              <h2 className="mb-3 text-lg font-semibold">Violations by policy category</h2>
              {o.category_distribution.length === 0 ? <p className="text-sm text-ink-400">No violations recorded.</p> : (
                <div style={{ height: Math.max(160, o.category_distribution.length * 38) }}>
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={o.category_distribution} layout="vertical" margin={{ left: narrow ? 0 : 40 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#E9E9EC" horizontal={false} />
                      <XAxis type="number" allowDecimals={false} tick={{ fontSize: 11 }} />
                      <YAxis type="category" dataKey="category" width={narrow ? 120 : 210} tick={{ fontSize: 11 }} /><Tooltip />
                      <Bar dataKey="count" fill="#151D2B" name="Violations" radius={[0, 3, 3, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              )}
            </section>
            <section className="card card-pad" aria-label="System health">
              <h2 className="mb-3 text-lg font-semibold">System health</h2>
              {system.data ? (
                <dl className="space-y-2.5 text-sm">
                  {[
                    ["Database", `${system.data.database.status} (${system.data.database.kind})`],
                    ["Evaluation engine", `${system.data.evaluation_engine.status} · ${system.data.engine_version}`],
                    ["Active policies", `${system.data.evaluation_engine.active_policies} of ${system.data.database.policies}`],
                    ["Invariants enforced", String(system.data.evaluation_engine.invariants_enforced)],
                    ["Avg. risk score", o.avg_risk_score === null ? "—" : o.avg_risk_score.toFixed(1)],
                    ["Avg. evaluation time", ms(o.avg_processing_ms)],
                    ["External API calls", system.data.integrations.external_network_calls],
                  ].map(([k, v]) => <div key={k} className="flex justify-between gap-3"><dt className="text-ink-400">{k}</dt><dd className="text-right font-medium">{v}</dd></div>)}
                </dl>
              ) : system.error ? <ErrorBanner message={system.error} onRetry={system.reload} /> : <Loading />}
            </section>
          </div>

          <section className="card overflow-hidden" aria-label="Recent evaluation activity">
            <div className="flex items-center justify-between px-5 pt-4"><h2 className="text-lg font-semibold">Recent activity</h2><Link className="text-sm text-brand" to="/history">View all</Link></div>
            <div className="overflow-x-auto">
              <table className="mt-2 w-full">
                <thead className="border-b border-line"><tr><th className="th">Conversation</th><th className="th">Status</th><th className="th">Severity</th><th className="th">Risk</th><th className="th">Violations</th><th className="th">When</th></tr></thead>
                <tbody className="divide-y divide-line">
                  {o.recent.map((r) => (
                    <tr key={r.evaluation_id} className="hover:bg-canvas">
                      <td className="td"><Link className="mono text-brand hover:underline" to={`/history/${r.evaluation_id}`}>{r.conversation_id}</Link></td>
                      <td className="td"><StatusBadge status={r.status} /></td><td className="td"><SeverityBadge severity={r.max_severity} /></td>
                      <td className="td"><RiskMeter score={r.risk_score} /></td><td className="td tabular-nums">{r.violation_count}</td><td className="td text-ink-400">{dateTime(r.created_at)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        </div>
      )}
    </>
  );
}
