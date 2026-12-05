import { Pencil, Plus } from "lucide-react";
import { useState } from "react";
import { SeverityBadge } from "../components/Badges";
import { ConfirmDialog } from "../components/ConfirmDialog";
import { useToast } from "../components/Toast";
import { PolicyEditor } from "../components/PolicyEditor";
import { ErrorBanner, Loading, PageHeader, Toggle } from "../components/ui";
import { useAsync } from "../hooks/useAsync";
import { ApiError, api } from "../services/api";
import type { Policy } from "../types";

export function PoliciesPage() {
  const policies = useAsync(() => api.policies(), []);
  const [editing, setEditing] = useState<Policy | "new" | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [pending, setPending] = useState<string | null>(null);
  const [confirmDisable, setConfirmDisable] = useState<Policy | null>(null);
  const toast = useToast();

  async function toggle(policy: Policy, enabled: boolean) {
    setPending(policy.id); setError(null);
    try { const updated = await api.setPolicyEnabled(policy.id, enabled); policies.reload(); toast.success(`${policy.id} ${enabled ? "enabled" : "disabled"} (now v${updated.version}). Applies to the next evaluation.`); }
    catch (err) { setError(err instanceof ApiError ? err.message : "Could not update the policy."); }
    finally { setPending(null); }
  }

  const list = policies.data ?? [];
  const categories = [...new Set(list.map((p) => p.category))].sort();
  return (
    <>
      <PageHeader title="Policy Management" subtitle="Policies are data: edits and toggles apply to the very next evaluation, and each evaluation records the policy versions it used."
        actions={<button className="btn-primary" onClick={() => setEditing("new")}><Plus size={16} />New policy</button>} />
      {(error || policies.error) && <ErrorBanner message={(error ?? policies.error)!} onRetry={policies.reload} />}
      {policies.loading && !policies.data ? <Loading /> : (
        <div className="card overflow-hidden"><div className="overflow-x-auto">
          <table className="w-full">
            <thead className="border-b border-line bg-canvas/60"><tr><th className="th">Policy</th><th className="th">Category</th><th className="th">Severity</th><th className="th">Rules</th><th className="th">Version</th><th className="th">Enabled</th><th className="th"><span className="sr-only">Actions</span></th></tr></thead>
            <tbody className="divide-y divide-line">
              {list.map((p) => (
                <tr key={p.id} className={p.enabled ? "" : "bg-canvas/70 text-ink-400"}>
                  <td className="td"><div className="font-medium">{p.name}</div><div className="mono text-xs text-ink-400">{p.id}{p.builtin ? " · default" : " · custom"}</div></td>
                  <td className="td text-sm">{p.category}</td><td className="td"><SeverityBadge severity={p.severity} /></td>
                  <td className="td tabular-nums">{p.rules.length}</td><td className="td mono">v{p.version}</td>
                  <td className="td"><Toggle checked={p.enabled} disabled={pending === p.id} label={`${p.enabled ? "Disable" : "Enable"} ${p.name}`} onChange={(v) => (v ? toggle(p, true) : setConfirmDisable(p))} /></td>
                  <td className="td text-right"><button className="btn-secondary !py-1" onClick={() => setEditing(p)} aria-label={`Edit ${p.name}`}><Pencil size={14} />Edit</button></td>
                </tr>
              ))}
            </tbody>
          </table></div></div>
      )}
      {confirmDisable && (
        <ConfirmDialog title={`Disable ${confirmDisable.name}?`} confirmLabel="Disable policy" danger onCancel={() => setConfirmDisable(null)}
          onConfirm={() => { const target = confirmDisable; setConfirmDisable(null); void toggle(target, false); }}>
          Conversations will no longer be checked against <span className="font-semibold text-ink">{confirmDisable.id}</span> ({confirmDisable.severity} severity) until you enable it again.
        </ConfirmDialog>)}
      {editing && <PolicyEditor policy={editing === "new" ? null : editing} categories={categories} onClose={() => setEditing(null)} onSaved={(saved) => { setEditing(null); policies.reload(); toast.success(`${saved.id} saved as v${saved.version}. Applies to the next evaluation.`); }} />}
    </>
  );
}
