import { CheckCircle2, Database, Loader2, ShieldCheck, Trash2, XCircle } from "lucide-react";
import { useState } from "react";
import { ConfirmDialog } from "../components/ConfirmDialog";
import { useToast } from "../components/Toast";
import { ErrorBanner, Loading, PageHeader } from "../components/ui";
import { useAsync } from "../hooks/useAsync";
import { ApiError, api } from "../services/api";

function Row({ label, value, ok }: { label: string; value: string; ok?: boolean }) {
  return (
    <div className="flex items-center justify-between gap-4 py-2.5 text-sm">
      <dt className="text-ink-400">{label}</dt>
      <dd className="flex items-center gap-1.5 text-right font-medium">
        {ok === true && <CheckCircle2 size={15} className="text-sev-ok" aria-hidden />}{ok === false && <XCircle size={15} className="text-sev-critical" aria-hidden />}{value}
      </dd>
    </div>
  );
}

export function SettingsPage() {
  const health = useAsync(() => api.health().catch(() => null), []);
  const system = useAsync(() => api.system(), []);
  const invariants = useAsync(() => api.invariants(), []);
  const openapi = useAsync(() => api.openapi(), []);
  const [message, setMessage] = useState<string | null>(null);
  const [confirmClear, setConfirmClear] = useState(false);
  const toast = useToast();
  const [busy, setBusy] = useState<string | null>(null);

  async function act(name: string, fn: () => Promise<string>) {
    setBusy(name); setMessage(null);
    try { toast.success(await fn()); system.reload(); }
    catch (err) { setMessage(err instanceof ApiError ? err.message : "Action failed."); }
    finally { setBusy(null); }
  }
  const clear = () => { setConfirmClear(false); void act("clear", async () => `Deleted ${(await api.clearEvaluations()).deleted} evaluations.`); };
  const endpoints = Object.entries(openapi.data?.paths ?? {}).flatMap(([path, methods]) => Object.entries(methods).map(([method, d]) => ({ path, method: method.toUpperCase(), summary: d.summary ?? "" })));

  if (system.loading && !system.data) return <Loading />;
  if (system.error && !system.data) return <ErrorBanner message={system.error} onRetry={system.reload} />;
  const s = system.data!;
  const h = health.data;
  return (
    <>
      <PageHeader title="Settings &amp; System Information" />
      <div className="mb-6 flex items-start gap-3 rounded-xl border border-sev-ok/30 bg-tint-ok px-5 py-4 text-sm text-sev-ok">
        <ShieldCheck className="mt-0.5 shrink-0" size={20} aria-hidden />
        <div><strong>No API key is required.</strong> Evaluation runs entirely offline with a deterministic rule engine. No transcript data leaves this machine; the optional LLM extension point is disabled and not installed.</div>
      </div>
      {message && <ErrorBanner message={message} />}
      <div className="grid gap-6 lg:grid-cols-2">
        <section className="card card-pad" aria-label="Status"><h2 className="mb-1 font-semibold">Status</h2>
          <dl className="divide-y divide-line">
            <Row label="Application version" value={s.version} /><Row label="Backend health" value={h ? h.status : "unreachable"} ok={h?.status === "ok"} />
            <Row label="Database" value={`${s.database.status} · ${s.database.kind} · ${s.database.evaluations} evaluations`} ok={s.database.status === "ok"} />
            <Row label="Evaluation engine" value={`${s.evaluation_engine.status} · ${s.engine_version}`} ok={s.evaluation_engine.status === "ready"} />
            <Row label="Active policies" value={`${s.evaluation_engine.active_policies} of ${s.database.policies}`} />
            <Row label="API integration" value={s.integrations.llm_extension} ok /><Row label="External network calls" value={s.integrations.external_network_calls} ok />
            <Row label="Offline mode" value={s.integrations.offline_mode ? "Active" : "Inactive"} ok={s.integrations.offline_mode} /><Row label="API key required" value={s.integrations.api_key_required ? "Yes" : "No"} ok={!s.integrations.api_key_required} />
            <Row label="Python" value={s.python} /><Row label="Platform" value={s.platform} />
          </dl></section>
        <div className="space-y-6">
          <section className="card card-pad" aria-label="Limits"><h2 className="mb-1 font-semibold">Enforced input limits</h2>
            <dl className="divide-y divide-line">{Object.entries(s.limits).map(([k, v]) => <Row key={k} label={k.replaceAll("_", " ")} value={v.toLocaleString()} />)}</dl></section>
          <section className="card card-pad" aria-label="Data management"><h2 className="mb-3 font-semibold">Data</h2>
            <div className="flex flex-wrap gap-2">
              <button className="btn-secondary" disabled={busy !== null} onClick={() => act("samples", async () => `Loaded ${(await api.loadSamples()).summary.total} sample conversations.`)}>
                {busy === "samples" ? <Loader2 size={15} className="animate-spin" /> : <Database size={15} />}Load sample data</button>
              <button className="btn-danger" disabled={busy !== null} onClick={() => setConfirmClear(true)}><Trash2 size={15} />Clear evaluation history</button></div></section>
        </div>
      </div>
      {confirmClear && <ConfirmDialog title="Clear evaluation history?" confirmLabel="Delete all evaluations" danger onCancel={() => setConfirmClear(false)} onConfirm={clear}>
        This permanently deletes every stored evaluation and violation from this installation. Policies and settings are kept.</ConfirmDialog>}
      <section className="card mt-6 overflow-hidden" aria-label="Invariants"><h2 className="px-5 pt-4 font-semibold">System invariants enforced at runtime</h2>
        <p className="px-5 pb-2 text-xs text-ink-400">Each is checked on every evaluation and covered by automated tests. Tests are empirical evidence, not mathematical proof; limits are stated per invariant.</p>
        <div className="divide-y divide-line">{invariants.data?.map((i) => (
          <details key={i.id} className="px-5 py-3 text-sm"><summary className="cursor-pointer font-medium"><span className="mono mr-2 text-brand">{i.id}</span>{i.name}</summary>
            <dl className="mt-2 space-y-1.5 text-ink-600"><div><dt className="inline font-semibold">Purpose: </dt><dd className="inline">{i.purpose}</dd></div>
              <div><dt className="inline font-semibold">Guarantee: </dt><dd className="inline">{i.guarantee}</dd></div><div><dt className="inline font-semibold">Limits: </dt><dd className="inline">{i.limits}</dd></div>
              <div><dt className="inline font-semibold">Verified by: </dt><dd className="mono inline text-xs">{i.tests}</dd></div></dl></details>))}</div></section>
      <section className="card mt-6 overflow-hidden" aria-label="API reference"><div className="flex items-center justify-between px-5 pt-4"><h2 className="font-semibold">API reference</h2>
        <span className="text-xs text-ink-400">Interactive docs: <a className="text-brand underline" href="/docs">/docs</a> (loads Swagger assets from a CDN, so needs internet) · raw schema: <a className="text-brand underline" href="/openapi.json">/openapi.json</a></span></div>
        <div className="max-h-80 overflow-auto"><table className="mt-2 w-full"><thead className="border-b border-line"><tr><th className="th">Method</th><th className="th">Path</th><th className="th">Summary</th></tr></thead>
          <tbody className="divide-y divide-line">{endpoints.map((e) => <tr key={e.method + e.path}><td className="td mono font-semibold">{e.method}</td><td className="td mono">{e.path}</td><td className="td text-ink-500">{e.summary}</td></tr>)}</tbody></table></div></section>
    </>
  );
}
