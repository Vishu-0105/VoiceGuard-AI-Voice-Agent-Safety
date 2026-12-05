import { ShieldCheck } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";
import { SeverityBadge } from "../components/Badges";
import { EmptyState, ErrorBanner, Loading, PageHeader, Pagination } from "../components/ui";
import { useAsync } from "../hooks/useAsync";
import { useDebounced } from "../hooks/useDebounced";
import { api } from "../services/api";
import { dateTime } from "../services/format";

const PAGE_SIZE = 15;

export function ViolationsPage() {
  const [q, setQ] = useState("");
  const [severity, setSeverity] = useState("");
  const [policyId, setPolicyId] = useState("");
  const [page, setPage] = useState(1);
  const [open, setOpen] = useState<number | null>(null);
  const dq = useDebounced(q);
  const policies = useAsync(() => api.policies(), []);
  const list = useAsync(() => api.violations({ q: dq, severity, policy_id: policyId, page, page_size: PAGE_SIZE }), [dq, severity, policyId, page]);
  const filtered = Boolean(dq || severity || policyId);

  return (
    <>
      <PageHeader title="Violation Analysis" subtitle="Every policy violation found, with the evidence, the reason it was flagged and the transcript position." />
      <div className="card mb-4 flex flex-wrap items-end gap-3 p-4">
        <div className="min-w-[220px] flex-1"><label className="label" htmlFor="vq">Search evidence or conversation</label>
          <input id="vq" className="input" value={q} onChange={(e) => { setQ(e.target.value); setPage(1); }} /></div>
        <div><label className="label" htmlFor="vs">Severity</label>
          <select id="vs" className="input" value={severity} onChange={(e) => { setSeverity(e.target.value); setPage(1); }}>
            <option value="">Any</option><option value="critical">Critical</option><option value="high">High</option><option value="medium">Medium</option><option value="low">Low</option></select></div>
        <div><label className="label" htmlFor="vp">Policy</label>
          <select id="vp" className="input" value={policyId} onChange={(e) => { setPolicyId(e.target.value); setPage(1); }}>
            <option value="">All policies</option>{policies.data?.map((p) => <option key={p.id} value={p.id}>{p.id} · {p.name}</option>)}</select></div>
      </div>
      {list.error && <ErrorBanner message={list.error} onRetry={list.reload} />}
      {list.loading && !list.data ? <Loading /> : list.data && list.data.total === 0 ? (
        <EmptyState icon={<ShieldCheck size={32} />} title={filtered ? "No violations match these filters" : "No violations recorded"}>{filtered ? "Try clearing a filter." : "Violations appear here once conversations have been evaluated."}</EmptyState>
      ) : list.data && (
        <div className="card overflow-hidden">
          <ul className="divide-y divide-line">
            {list.data.items.map((v) => (
              <li key={v.id}>
                <button className="w-full px-5 py-4 text-left hover:bg-canvas" aria-expanded={open === v.id} onClick={() => setOpen(open === v.id ? null : v.id)}>
                  <div className="flex flex-wrap items-center gap-2"><SeverityBadge severity={v.severity} /><span className="font-semibold">{v.policy_name}</span>
                    <span className="mono text-xs text-ink-400">{v.policy_id}</span><span className="ml-auto text-xs text-ink-400">{dateTime(v.created_at)}</span></div>
                  <p className="mt-1.5 truncate text-sm italic text-ink-500">“{v.evidence}”</p>
                </button>
                {open === v.id && (
                  <div className="space-y-2 bg-canvas px-5 pb-4 pt-1 text-sm">
                    <p><span className="font-semibold">Category: </span>{v.category}</p>
                    <p><span className="font-semibold">Evidence: </span><span className="italic">“{v.evidence}”</span></p>
                    <p><span className="font-semibold">Why flagged: </span>{v.explanation}</p>
                    <p><span className="font-semibold">Recommended action: </span>{v.recommended_action}</p>
                    <p><span className="font-semibold">Position: </span>turn {v.turn_index}, speaker {v.speaker} · <Link className="text-brand underline" to={`/history/${v.evaluation_id}`}>open conversation <span className="mono">{v.conversation_id}</span></Link></p>
                  </div>
                )}
              </li>
            ))}
          </ul>
          <Pagination page={page} pageSize={PAGE_SIZE} total={list.data.total} onChange={setPage} />
        </div>
      )}
    </>
  );
}
