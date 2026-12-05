import { Link } from "react-router-dom";
import { ms, dateTime } from "../services/format";
import type { EvaluationResult } from "../types";
import { RiskMeter, SeverityBadge, StatusBadge } from "./Badges";
import { TranscriptView } from "./TranscriptView";
import { Metric } from "./ui";

export function ResultView({ result, showLink = true }: { result: EvaluationResult; showLink?: boolean }) {
  return (
    <div className="space-y-5">
      <div className="card card-pad">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <div className="flex items-center gap-3">
              <StatusBadge status={result.status} />
              <span className="mono font-medium">{result.conversation_id}</span>
            </div>
            <p className="mt-2 max-w-2xl text-sm text-ink-500">{result.explanation}</p>
            {result.error && <p className="mt-2 text-sm text-sev-critical">Error: {result.error}</p>}
          </div>
          {showLink && <Link className="btn-secondary" to={`/history/${result.evaluation_id}`}>Open full record</Link>}
        </div>
        <dl className="mt-5 grid grid-cols-2 gap-4 border-t border-line pt-4 sm:grid-cols-4 lg:grid-cols-6">
          <Metric label="Risk score" value={<RiskMeter score={result.risk_score} />} />
          <Metric label="Max severity" value={<SeverityBadge severity={result.max_severity} />} />
          <Metric label="Violations" value={result.violations.length} />
          <Metric label="Turns" value={result.turn_count} />
          <Metric label="Processing" value={ms(result.processing_ms)} />
          <Metric label="Engine" value={<span className="mono text-sm">{result.engine_version}</span>} />
        </dl>
        <p className="mono mt-4 text-xs text-ink-400">
          {result.evaluation_id} · {dateTime(result.created_at)} · {result.policies_evaluated.length} policies evaluated
        </p>
        {result.warnings.map((w) => <p key={w} className="mt-2 rounded bg-tint-medium px-3 py-2 text-xs text-sev-medium">{w}</p>)}
      </div>

      <div className="grid gap-5 lg:grid-cols-5">
        <section className="space-y-3 lg:col-span-3" aria-label="Violations">
          <h2 className="text-sm font-semibold uppercase tracking-wide text-ink-400">Violations ({result.violations.length})</h2>
          {result.violations.length === 0 && (
            <div className="card card-pad text-sm text-ink-500">
              {result.status === "failed" ? "The conversation could not be assessed, so it is not reported as safe." : "No active policy was violated."}
            </div>
          )}
          {result.violations.map((v, i) => (
            <article key={`${v.policy_id}-${v.turn_index}-${i}`} className="card card-pad">
              <div className="flex flex-wrap items-center gap-2">
                <SeverityBadge severity={v.severity} />
                <h3 className="font-semibold">{v.policy_name}</h3>
                <span className="mono text-xs text-ink-400">{v.policy_id} v{v.policy_version}</span>
              </div>
              <p className="mt-0.5 text-xs text-ink-400">{v.category} · turn {v.turn_index} · {v.speaker}{v.related_turn_indices.length > 0 && ` · related turn ${v.related_turn_indices.join(", ")}`}</p>
              <blockquote className="mt-3 border-l-2 border-ink-300 pl-3 text-sm italic text-ink-600">“{v.evidence}”</blockquote>
              <p className="mt-3 text-sm"><span className="font-semibold">Why flagged: </span>{v.explanation}</p>
              <p className="mt-2 text-sm"><span className="font-semibold">Recommended action: </span>{v.recommended_action}</p>
              {v.excerpt.length > 0 && (
                <details className="mt-3 text-sm">
                  <summary className="cursor-pointer text-brand">Surrounding excerpt</summary>
                  <div className="mt-2"><TranscriptView turns={v.excerpt} violations={[v]} /></div>
                </details>
              )}
            </article>
          ))}
        </section>
        <section className="lg:col-span-2" aria-label="Transcript">
          <h2 className="mb-3 text-sm font-semibold uppercase tracking-wide text-ink-400">Transcript</h2>
          <div className="card max-h-[640px] overflow-y-auto p-3"><TranscriptView turns={result.transcript} violations={result.violations} /></div>
        </section>
      </div>
    </div>
  );
}
