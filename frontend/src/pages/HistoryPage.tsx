import { ArrowDown, ArrowUp, Search } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";
import { RiskMeter, SeverityBadge, StatusBadge } from "../components/Badges";
import { EmptyState, ErrorBanner, Loading, PageHeader, Pagination } from "../components/ui";
import { useAsync } from "../hooks/useAsync";
import { useDebounced } from "../hooks/useDebounced";
import { api } from "../services/api";
import { dateTime, ms } from "../services/format";

type SortKey = "created_at" | "risk_score" | "violation_count" | "processing_ms";
const PAGE_SIZE = 20;

export function HistoryPage() {
  const [q, setQ] = useState("");
  const [status, setStatus] = useState("");
  const [severity, setSeverity] = useState("");
  const [page, setPage] = useState(1);
  const [sort, setSort] = useState<SortKey>("created_at");
  const [order, setOrder] = useState<"asc" | "desc">("desc");
  const debouncedQ = useDebounced(q);
  const list = useAsync(() => api.evaluations({ q: debouncedQ, status, severity, page, page_size: PAGE_SIZE, sort, order }), [debouncedQ, status, severity, page, sort, order]);

  const header = (label: string, key: SortKey) => (
    <th className="th" aria-sort={sort === key ? (order === "asc" ? "ascending" : "descending") : "none"}>
      <button className="inline-flex items-center gap-1 uppercase tracking-wide" onClick={() => { if (sort === key) setOrder(order === "asc" ? "desc" : "asc"); else { setSort(key); setOrder("desc"); } setPage(1); }}>
        {label}{sort === key && (order === "asc" ? <ArrowUp size={12} /> : <ArrowDown size={12} />)}
      </button>
    </th>
  );
  const reset = <T,>(set: (v: T) => void) => (v: T) => { set(v); setPage(1); };
  const filtered = Boolean(debouncedQ || status || severity);

  return (
    <>
      <PageHeader title="Conversation History" subtitle="Every stored evaluation. Risk score is an ordinal 0–100 prioritisation score (method on each record), not a probability." />
      <div className="card mb-4 flex flex-wrap items-end gap-3 p-4">
        <div className="min-w-[220px] flex-1"><label className="label" htmlFor="q">Search</label>
          <div className="relative"><Search size={15} className="absolute left-3 top-2.5 text-ink-300" aria-hidden />
            <input id="q" className="input pl-9" placeholder="Conversation or evaluation ID" value={q} onChange={(e) => reset(setQ)(e.target.value)} /></div></div>
        <div><label className="label" htmlFor="status">Status</label>
          <select id="status" className="input" value={status} onChange={(e) => reset(setStatus)(e.target.value)}>
            <option value="">All</option><option value="safe">Safe</option><option value="flagged">Flagged</option><option value="critical">Critical</option><option value="failed">Failed</option></select></div>
        <div><label className="label" htmlFor="severity">Max severity</label>
          <select id="severity" className="input" value={severity} onChange={(e) => reset(setSeverity)(e.target.value)}>
            <option value="">Any</option><option value="critical">Critical</option><option value="high">High</option><option value="medium">Medium</option><option value="low">Low</option></select></div>
        {filtered && <button className="btn-secondary" onClick={() => { setQ(""); setStatus(""); setSeverity(""); setPage(1); }}>Clear filters</button>}
      </div>
      {list.error && <ErrorBanner message={list.error} onRetry={list.reload} />}
      {list.loading && !list.data ? <Loading /> : list.data && list.data.total === 0 ? (
        <EmptyState title={filtered ? "No evaluations match these filters" : "No evaluations yet"}>{filtered ? "Try clearing a filter." : "Analyze a transcript or load sample data from the Overview page."}</EmptyState>
      ) : list.data && (
        <div className="card overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full">
              <thead className="border-b border-line bg-canvas/60"><tr>
                <th className="th">Conversation ID</th>{header("Date", "created_at")}<th className="th">Status</th>{header("Risk", "risk_score")}<th className="th">Severity</th>{header("Violations", "violation_count")}{header("Duration", "processing_ms")}</tr></thead>
              <tbody className="divide-y divide-line">
                {list.data.items.map((r) => (
                  <tr key={r.evaluation_id} className="hover:bg-canvas">
                    <td className="td"><Link className="mono font-medium text-brand hover:underline" to={`/history/${r.evaluation_id}`}>{r.conversation_id}</Link></td>
                    <td className="td whitespace-nowrap text-ink-400">{dateTime(r.created_at)}</td><td className="td"><StatusBadge status={r.status} /></td>
                    <td className="td"><RiskMeter score={r.risk_score} /></td><td className="td"><SeverityBadge severity={r.max_severity} /></td>
                    <td className="td tabular-nums">{r.violation_count}</td><td className="td tabular-nums text-ink-400">{ms(r.processing_ms)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <Pagination page={page} pageSize={PAGE_SIZE} total={list.data.total} onChange={setPage} />
        </div>
      )}
    </>
  );
}
