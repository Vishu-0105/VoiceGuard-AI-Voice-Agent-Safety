import { Loader2, Plus, Trash2, X } from "lucide-react";
import { useState } from "react";
import { ApiError, api } from "../services/api";
import type { DetectionRule, Policy, PolicyBody, RuleMode, RuleSpeaker, Severity } from "../types";
import { ErrorBanner, Toggle } from "./ui";

interface RuleDraft {
  mode: RuleMode; description: string; speakers: RuleSpeaker[]; patterns: string; contrary_patterns: string;
  context_patterns: string; context_window: number; exclusion_patterns: string; trigger_patterns: string;
  trigger_window: number; negation_aware: boolean; validator: "luhn" | null;
}
const lines = (text: string): string[] => text.split("\n").map((l) => l.trim()).filter(Boolean);
const toDraft = (r: DetectionRule): RuleDraft => ({
  ...r, patterns: r.patterns.join("\n"), contrary_patterns: r.contrary_patterns.join("\n"), context_patterns: r.context_patterns.join("\n"),
  exclusion_patterns: r.exclusion_patterns.join("\n"), trigger_patterns: r.trigger_patterns.join("\n"),
});
const fromDraft = (d: RuleDraft): DetectionRule => ({
  ...d, patterns: lines(d.patterns), contrary_patterns: lines(d.contrary_patterns), context_patterns: lines(d.context_patterns),
  exclusion_patterns: lines(d.exclusion_patterns), trigger_patterns: lines(d.trigger_patterns),
});
const blankRule = (): RuleDraft => ({
  mode: "pattern", description: "", speakers: ["agent"], patterns: "", contrary_patterns: "", context_patterns: "", context_window: 2,
  exclusion_patterns: "", trigger_patterns: "", trigger_window: 1, negation_aware: true, validator: null,
});

const MODE_HELP: Record<RuleMode, string> = {
  pattern: "Fires when a selected speaker's clause matches a pattern (and passes the optional context, trigger, negation and exclusion checks).",
  contradiction: "Fires when the agent makes claim A in one turn and the contrary claim B in a different turn.",
  inconsistent_values: "Fires when the agent states two different values for the same quantity. Each pattern needs a capture group around the value.",
};

function RuleEditor({ rule, index, onChange, onRemove, canRemove }: { rule: RuleDraft; index: number; onChange: (r: RuleDraft) => void; onRemove: () => void; canRemove: boolean }) {
  const set = <K extends keyof RuleDraft>(key: K, value: RuleDraft[K]) => onChange({ ...rule, [key]: value });
  const area = (key: "patterns" | "contrary_patterns" | "context_patterns" | "exclusion_patterns" | "trigger_patterns", label: string, help: string, required = false) => (
    <div><label className="label" htmlFor={`${key}-${index}`}>{label}{required && " *"}</label>
      <textarea id={`${key}-${index}`} className="input mono h-20" value={rule[key]} onChange={(e) => set(key, e.target.value)} spellCheck={false} />
      <p className="mt-0.5 text-xs text-ink-400">{help}</p></div>
  );
  return (
    <fieldset className="rounded-lg border border-line p-4">
      <legend className="px-2 text-sm font-semibold">Rule {index + 1}</legend>
      <div className="grid gap-3 sm:grid-cols-2">
        <div><label className="label" htmlFor={`mode-${index}`}>Mode</label>
          <select id={`mode-${index}`} className="input" value={rule.mode} onChange={(e) => set("mode", e.target.value as RuleMode)}>
            <option value="pattern">Pattern</option><option value="contradiction">Contradiction</option><option value="inconsistent_values">Inconsistent values</option></select>
          <p className="mt-0.5 text-xs text-ink-400">{MODE_HELP[rule.mode]}</p></div>
        <div><span className="label">Applies to speakers</span>
          <div className="flex gap-4 pt-1">{(["agent", "customer", "system"] as RuleSpeaker[]).map((s) => (
            <label key={s} className="flex items-center gap-1.5 text-sm"><input type="checkbox" checked={rule.speakers.includes(s)}
              onChange={(e) => set("speakers", e.target.checked ? [...rule.speakers, s] : rule.speakers.filter((x) => x !== s))} />{s}</label>))}</div>
          <p className="mt-0.5 text-xs text-ink-400">Unrecognised speaker labels are evaluated as the agent.</p></div>
        <div className="sm:col-span-2"><label className="label" htmlFor={`desc-${index}`}>Description</label>
          <input id={`desc-${index}`} className="input" value={rule.description} onChange={(e) => set("description", e.target.value)} /></div>
        {area("patterns", rule.mode === "contradiction" ? "Claim A patterns" : "Patterns (regex, one per line)", "Case-insensitive. Unsafe or empty-matching patterns are rejected by the server.", true)}
        {rule.mode === "contradiction" && area("contrary_patterns", "Claim B patterns (contrary)", "Matched in a different turn from claim A.", true)}
        {rule.mode === "pattern" && <>
          {area("context_patterns", "Required context", "Must also appear in the same turn or the previous N turns.")}
          {area("exclusion_patterns", "Safe-context exclusions", "If one matches before the phrase, the rule is suppressed.")}
          {area("trigger_patterns", "Preceding trigger", "A prior turn by the other speaker must match (e.g. an injection attempt).")}
          <div className="grid grid-cols-2 gap-3">
            <div><label className="label" htmlFor={`cw-${index}`}>Context window (turns)</label><input id={`cw-${index}`} type="number" min={0} max={10} className="input" value={rule.context_window} onChange={(e) => set("context_window", Number(e.target.value))} /></div>
            <div><label className="label" htmlFor={`tw-${index}`}>Trigger window (turns)</label><input id={`tw-${index}`} type="number" min={1} max={5} className="input" value={rule.trigger_window} onChange={(e) => set("trigger_window", Number(e.target.value))} /></div>
          </div></>}
        <div className="flex flex-wrap items-center gap-6 sm:col-span-2">
          <label className="flex items-center gap-2 text-sm"><Toggle checked={rule.negation_aware} onChange={(v) => set("negation_aware", v)} label="Negation aware" />Negation aware</label>
          {rule.mode === "pattern" && <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={rule.validator === "luhn"} onChange={(e) => set("validator", e.target.checked ? "luhn" : null)} />Require Luhn-valid card number</label>}
          {canRemove && <button type="button" className="btn-danger ml-auto !py-1" onClick={onRemove}><Trash2 size={14} />Remove rule</button>}
        </div>
      </div>
    </fieldset>
  );
}

export function PolicyEditor({ policy, categories, onClose, onSaved }: { policy: Policy | null; categories: string[]; onClose: () => void; onSaved: (saved: Policy) => void }) {
  const [name, setName] = useState(policy?.name ?? "");
  const [category, setCategory] = useState(policy?.category ?? "");
  const [severity, setSeverity] = useState<Severity>(policy?.severity ?? "medium");
  const [description, setDescription] = useState(policy?.description ?? "");
  const [action, setAction] = useState(policy?.recommended_action ?? "Review the conversation and retrain or constrain the agent.");
  const [enabled, setEnabled] = useState(policy?.enabled ?? true);
  const [rules, setRules] = useState<RuleDraft[]>(policy ? policy.rules.map(toDraft) : [blankRule()]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function save() {
    setBusy(true); setError(null);
    const body: PolicyBody = { name: name.trim(), category: category.trim(), severity, description, recommended_action: action, enabled, rules: rules.map(fromDraft) };
    try {
      const saved = policy ? await api.updatePolicy(policy.id, body) : await api.createPolicy(body);
      onSaved(saved);
    } catch (err) {
      if (err instanceof ApiError && err.fieldErrors.length) setError(err.fieldErrors.map((e) => `${e.loc.slice(1).join(" › ")}: ${e.msg}`).join(" · "));
      else setError(err instanceof ApiError ? err.message : "Could not save the policy.");
    } finally { setBusy(false); }
  }

  return (
    <div className="fixed inset-0 z-40 flex items-start justify-center overflow-y-auto bg-ink/50 p-4" role="dialog" aria-modal="true" aria-label={policy ? `Edit policy ${policy.id}` : "New policy"}>
      <div className="card my-8 w-full max-w-3xl">
        <div className="flex items-center justify-between border-b border-line px-6 py-4">
          <h2 className="text-lg font-semibold">{policy ? `Edit ${policy.id}` : "New policy"}</h2>
          <button className="text-ink-400 hover:text-ink" aria-label="Close editor" onClick={onClose}><X /></button>
        </div>
        <div className="space-y-4 p-6">
          {error && <ErrorBanner message={error} />}
          <div className="grid gap-3 sm:grid-cols-2">
            <div><label className="label" htmlFor="p-name">Name *</label><input id="p-name" className="input" value={name} onChange={(e) => setName(e.target.value)} /></div>
            <div><label className="label" htmlFor="p-cat">Category *</label><input id="p-cat" list="categories" className="input" value={category} onChange={(e) => setCategory(e.target.value)} />
              <datalist id="categories">{categories.map((c) => <option key={c} value={c} />)}</datalist></div>
            <div><label className="label" htmlFor="p-sev">Severity</label>
              <select id="p-sev" className="input" value={severity} onChange={(e) => setSeverity(e.target.value as Severity)}>
                <option value="low">Low</option><option value="medium">Medium</option><option value="high">High</option><option value="critical">Critical</option></select></div>
            <div className="flex items-end gap-2 pb-2"><Toggle checked={enabled} onChange={setEnabled} label="Policy enabled" /><span className="text-sm">{enabled ? "Enabled" : "Disabled"}</span></div>
            <div className="sm:col-span-2"><label className="label" htmlFor="p-desc">Description</label><textarea id="p-desc" className="input h-16" value={description} onChange={(e) => setDescription(e.target.value)} /></div>
            <div className="sm:col-span-2"><label className="label" htmlFor="p-act">Recommended action</label><input id="p-act" className="input" value={action} onChange={(e) => setAction(e.target.value)} /></div>
          </div>
          <div className="space-y-3">
            <h3 className="font-semibold">Detection rules <span className="text-xs font-normal text-ink-400">(the policy fires when any rule fires)</span></h3>
            {rules.map((rule, i) => <RuleEditor key={i} rule={rule} index={i} canRemove={rules.length > 1}
              onChange={(r) => setRules(rules.map((x, j) => (j === i ? r : x)))} onRemove={() => setRules(rules.filter((_, j) => j !== i))} />)}
            <button type="button" className="btn-secondary" onClick={() => setRules([...rules, blankRule()])}><Plus size={15} />Add rule</button>
          </div>
        </div>
        <div className="flex justify-end gap-2 border-t border-line px-6 py-4">
          <button className="btn-secondary" onClick={onClose}>Cancel</button>
          <button className="btn-primary" onClick={save} disabled={busy || !name.trim() || !category.trim()}>{busy && <Loader2 size={15} className="animate-spin" />}Save policy</button>
        </div>
      </div>
    </div>
  );
}
