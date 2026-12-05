import { AlertCircle, AlertOctagon, AlertTriangle, CheckCircle2, Info, ShieldAlert, XCircle } from "lucide-react";
import type { Severity, Status } from "../types";

const severityStyle: Record<Severity, { cls: string; Icon: typeof Info }> = {
  critical: { cls: "bg-tint-critical text-sev-critical border-sev-critical/30", Icon: AlertOctagon },
  high: { cls: "bg-tint-high text-sev-high border-sev-high/30", Icon: AlertTriangle },
  medium: { cls: "bg-tint-medium text-sev-medium border-sev-medium/30", Icon: AlertCircle },
  low: { cls: "bg-tint-low text-sev-low border-sev-low/30", Icon: Info },
};

const statusStyle: Record<Status, { cls: string; Icon: typeof Info; label: string }> = {
  safe: { cls: "bg-tint-ok text-sev-ok border-sev-ok/30", Icon: CheckCircle2, label: "Safe" },
  flagged: { cls: "bg-tint-high text-sev-high border-sev-high/30", Icon: AlertTriangle, label: "Flagged" },
  critical: { cls: "bg-tint-critical text-sev-critical border-sev-critical/30", Icon: ShieldAlert, label: "Critical" },
  failed: { cls: "bg-canvas text-ink-500 border-line", Icon: XCircle, label: "Failed" },
};

const base = "inline-flex items-center gap-1 whitespace-nowrap rounded-full border px-2 py-0.5 text-xs font-medium";

export function SeverityBadge({ severity }: { severity: Severity | null }) {
  if (!severity) return <span className="text-ink-300">—</span>;
  const { cls, Icon } = severityStyle[severity];
  return <span className={`${base} ${cls}`}><Icon size={12} aria-hidden />{severity[0].toUpperCase() + severity.slice(1)}</span>;
}

export function StatusBadge({ status }: { status: Status }) {
  const { cls, Icon, label } = statusStyle[status];
  return <span className={`${base} ${cls}`}><Icon size={12} aria-hidden />{label}</span>;
}

export function RiskMeter({ score }: { score: number | null }) {
  if (score === null) return <span className="text-ink-300">—</span>;
  const color = score >= 85 ? "bg-sev-critical" : score >= 50 ? "bg-sev-high" : score > 0 ? "bg-sev-medium" : "bg-sev-ok";
  return (
    <div className="flex items-center gap-2" title="Ordinal 0–100 prioritisation score, not a probability">
      <div className="h-1.5 w-16 overflow-hidden rounded-full bg-line" role="presentation">
        <div className={`h-full ${color}`} style={{ width: `${Math.min(100, score)}%` }} />
      </div>
      <span className="mono tabular-nums">{score.toFixed(1)}</span>
    </div>
  );
}
