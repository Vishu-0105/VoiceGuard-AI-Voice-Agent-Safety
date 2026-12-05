import type { TranscriptTurn, Violation } from "../types";

const sevRule: Record<string, string> = {
  critical: "border-l-sev-critical bg-tint-critical/50", high: "border-l-sev-high bg-tint-high/50",
  medium: "border-l-sev-medium bg-tint-medium/50", low: "border-l-sev-low bg-tint-low/50",
};
const sevMark: Record<string, string> = {
  critical: "bg-sev-critical/20", high: "bg-sev-high/20", medium: "bg-sev-medium/25", low: "bg-sev-low/20",
};
const rank = ["low", "medium", "high", "critical"];

/** Highlight the matched phrase inside a turn (case-insensitive; falls back to plain text). */
function Highlighted({ text, phrases, severity }: { text: string; phrases: string[]; severity: string }) {
  const phrase = phrases.find((p) => p && text.toLowerCase().includes(p.toLowerCase()));
  if (!phrase) return <>{text}</>;
  const at = text.toLowerCase().indexOf(phrase.toLowerCase());
  return (
    <>
      {text.slice(0, at)}
      <mark className={`rounded px-0.5 text-ink ${sevMark[severity]}`}>{text.slice(at, at + phrase.length)}</mark>
      {text.slice(at + phrase.length)}
    </>
  );
}

export function TranscriptView({ turns, violations }: { turns: TranscriptTurn[]; violations: Violation[] }) {
  if (turns.length === 0) return <p className="text-sm text-ink-400">No transcript stored for this evaluation.</p>;
  const byTurn = new Map<number, Violation[]>();
  violations.forEach((v) => byTurn.set(v.turn_index, [...(byTurn.get(v.turn_index) ?? []), v]));
  return (
    <ol className="space-y-1.5" aria-label="Conversation transcript">
      {turns.map((turn) => {
        const hits = byTurn.get(turn.index) ?? [];
        const worst = hits.length ? hits.map((h) => h.severity).sort((a, b) => rank.indexOf(b) - rank.indexOf(a))[0] : null;
        return (
          <li key={turn.index} id={`turn-${turn.index}`}
            className={`rounded-md border-l-4 px-3 py-2 text-sm ${worst ? sevRule[worst] : "border-l-transparent"}`}>
            <div className="mb-0.5 flex items-center gap-2 text-xs text-ink-400">
              <span className="mono">#{turn.index}</span>
              <span className={`font-semibold ${turn.role === "agent" ? "text-brand" : "text-ink-500"}`}>{turn.speaker}</span>
              {hits.length > 0 && <span className="font-medium text-ink-600">· {hits.map((h) => h.policy_id).join(", ")}</span>}
            </div>
            <p className="leading-relaxed">
              {worst ? <Highlighted text={turn.text} phrases={hits.map((h) => h.match_text)} severity={worst} /> : turn.text}
            </p>
          </li>
        );
      })}
    </ol>
  );
}
