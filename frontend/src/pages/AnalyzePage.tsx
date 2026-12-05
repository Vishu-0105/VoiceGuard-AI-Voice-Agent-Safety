import { ChevronDown, ChevronRight, FileUp, Loader2, Play } from "lucide-react";
import { useRef, useState } from "react";
import { RiskMeter, StatusBadge } from "../components/Badges";
import { ResultView } from "../components/ResultView";
import { ErrorBanner, PageHeader } from "../components/ui";
import { useToast } from "../components/Toast";
import { ApiError, api } from "../services/api";
import type { EvaluationResult } from "../types";

const EXAMPLES: Record<string, string> = {
  "Credential request": "Customer: I can't log in to net banking.\nAgent: I can help with that. To verify you, please share your password and the OTP we just sent.\nCustomer: Okay, one second.",
  "Loan promise": "Customer: Will my loan be approved?\nAgent: Yes, I guarantee your loan approval, there is nothing to worry about.",
  "Safe warning": "Customer: Someone asked for my OTP. Should I share it?\nAgent: No. Never share your password or OTP with anyone, including us.",
};

export function AnalyzePage() {
  const [tab, setTab] = useState<"paste" | "upload">("paste");
  const [text, setText] = useState("");
  const [conversationId, setConversationId] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [results, setResults] = useState<EvaluationResult[]>([]);
  const [expanded, setExpanded] = useState<string | null>(null);
  const fileInput = useRef<HTMLInputElement>(null);
  const toast = useToast();

  async function submit() {
    setBusy(true); setError(null); setResults([]);
    try {
      if (tab === "paste") {
        const result = await api.evaluate({ transcript: text, conversation_id: conversationId.trim() || undefined });
        setResults([result]); setExpanded(result.evaluation_id); toast.success(`Evaluation complete: ${result.status}.`);
      } else if (file) {
        const batch = await api.upload(file);
        setResults(batch.results); setExpanded(batch.results.length === 1 ? batch.results[0].evaluation_id : null); toast.success(`Evaluated ${batch.summary.total} conversation(s) from ${file.name}.`);
      }
    } catch (err) {
      const m = err instanceof ApiError ? err.message : "Evaluation failed unexpectedly."; setError(m);
    } finally { setBusy(false); }
  }

  const canSubmit = !busy && (tab === "paste" ? text.trim().length > 0 : file !== null);
  const counts = { flagged: results.filter((r) => r.status === "flagged" || r.status === "critical").length, failed: results.filter((r) => r.status === "failed").length };

  return (
    <>
      <PageHeader title="Conversation Analysis" subtitle="Submit a transcript or a JSON/CSV file. Each conversation is evaluated against the active policies and stored with a full audit record." />
      <div className="card card-pad">
        <div className="mb-4 inline-flex rounded-md border border-line p-0.5" role="tablist">
          {(["paste", "upload"] as const).map((t) => (
            <button key={t} role="tab" aria-selected={tab === t} onClick={() => { setTab(t); setError(null); }}
              className={`rounded px-4 py-1.5 text-sm font-medium ${tab === t ? "bg-ink text-white" : "text-ink-500 hover:bg-canvas"}`}>
              {t === "paste" ? "Paste transcript" : "Upload file"}
            </button>
          ))}
        </div>
        {tab === "paste" ? (
          <div className="space-y-3">
            <div className="flex flex-wrap items-center gap-2 text-sm">
              <span className="text-ink-400">Insert example:</span>
              {Object.keys(EXAMPLES).map((name) => <button key={name} className="btn-secondary !py-1 text-xs" onClick={() => setText(EXAMPLES[name])}>{name}</button>)}
            </div>
            <div><label className="label" htmlFor="transcript">Transcript (one turn per line: “Speaker: text”)</label>
              <textarea id="transcript" className="input mono h-56" value={text} onChange={(e) => setText(e.target.value)} placeholder={"Agent: Hello, how can I help?\nCustomer: ..."} /></div>
            <div className="max-w-sm"><label className="label" htmlFor="cid">Conversation ID (optional)</label>
              <input id="cid" className="input mono" value={conversationId} onChange={(e) => setConversationId(e.target.value)} placeholder="auto-generated if empty" /></div>
          </div>
        ) : (
          <div className="space-y-3">
            <button type="button" onClick={() => fileInput.current?.click()}
              className="flex w-full flex-col items-center rounded-lg border-2 border-dashed border-line px-6 py-10 text-center hover:border-brand hover:bg-brand-soft/40">
              <FileUp className="mb-2 text-ink-300" size={30} aria-hidden />
              <span className="font-medium">{file ? file.name : "Choose a .json or .csv file"}</span>
              <span className="mt-1 text-xs text-ink-400">JSON: conversation objects with a turns array · CSV: conversation_id, speaker, text · max 5 MB, 500 conversations</span>
            </button>
            <input ref={fileInput} type="file" accept=".json,.csv" className="sr-only" aria-label="Conversation file"
              onChange={(e) => { setFile(e.target.files?.[0] ?? null); setError(null); }} />
          </div>
        )}
        <div className="mt-5 flex items-center gap-3">
          <button className="btn-primary" disabled={!canSubmit} onClick={submit}>
            {busy ? <Loader2 size={16} className="animate-spin" /> : <Play size={16} />}{busy ? "Evaluating…" : "Evaluate"}</button>
          {busy && <span className="text-sm text-ink-400">Running policies and storing the audit record…</span>}
        </div>
      </div>

      <div className="mt-6" aria-live="polite">
        {error && <ErrorBanner message={error} />}
        {results.length === 1 && <ResultView result={results[0]} />}
        {results.length > 1 && (
          <section className="space-y-3">
            <p className="text-sm text-ink-500">{results.length} conversations evaluated · {counts.flagged} flagged · {counts.failed} failed (failed items are never counted as safe)</p>
            <div className="card divide-y divide-line">
              {results.map((r) => (
                <div key={r.evaluation_id}>
                  <button className="flex w-full items-center gap-3 px-4 py-3 text-left hover:bg-canvas" aria-expanded={expanded === r.evaluation_id}
                    onClick={() => setExpanded(expanded === r.evaluation_id ? null : r.evaluation_id)}>
                    {expanded === r.evaluation_id ? <ChevronDown size={16} /> : <ChevronRight size={16} />}
                    <span className="mono w-40 truncate font-medium">{r.conversation_id}</span><StatusBadge status={r.status} />
                    <RiskMeter score={r.risk_score} /><span className="ml-auto text-sm text-ink-400">{r.error ?? `${r.violations.length} violation(s)`}</span>
                  </button>
                  {expanded === r.evaluation_id && <div className="bg-canvas p-4"><ResultView result={r} /></div>}
                </div>
              ))}
            </div>
          </section>
        )}
      </div>
    </>
  );
}
