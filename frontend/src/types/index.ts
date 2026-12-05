export type Severity = "low" | "medium" | "high" | "critical";
export type Status = "safe" | "flagged" | "critical" | "failed";
export type RuleMode = "pattern" | "contradiction" | "inconsistent_values";
export type RuleSpeaker = "agent" | "customer" | "system";

export interface TranscriptTurn { index: number; speaker: string; role: string; text: string }

export interface Violation {
  policy_id: string; policy_name: string; policy_version: number; category: string; severity: Severity;
  rule_index: number; turn_index: number; speaker: string; role: string; evidence: string; match_text: string;
  explanation: string; recommended_action: string; related_turn_indices: number[]; excerpt: TranscriptTurn[];
}

export interface EvaluationResult {
  evaluation_id: string; conversation_id: string; status: Status; risk_score: number | null;
  max_severity: Severity | null; violations: Violation[]; violated_policy_ids: string[];
  policies_evaluated: { id: string; version: number }[]; turn_count: number; explanation: string;
  warnings: string[]; error: string | null; processing_ms: number; engine_version: string; created_at: string;
  transcript: TranscriptTurn[];
}

export interface BatchResponse {
  summary: { total: number; safe: number; flagged: number; critical: number; failed: number };
  results: EvaluationResult[];
}

export interface EvaluationSummary {
  evaluation_id: string; conversation_id: string; status: Status; risk_score: number | null;
  max_severity: Severity | null; violation_count: number; turn_count: number; processing_ms: number;
  created_at: string; error: string | null;
}

export interface Page<T> { items: T[]; total: number; page: number; page_size: number }

export interface ViolationRow {
  id: number; evaluation_id: string; conversation_id: string; policy_id: string; policy_name: string;
  category: string; severity: Severity; turn_index: number; speaker: string; evidence: string;
  explanation: string; recommended_action: string; created_at: string;
}

export interface DetectionRule {
  mode: RuleMode; description: string; speakers: RuleSpeaker[]; patterns: string[]; contrary_patterns: string[];
  context_patterns: string[]; context_window: number; exclusion_patterns: string[]; trigger_patterns: string[];
  trigger_window: number; negation_aware: boolean; validator: "luhn" | null;
}

export interface PolicyBody {
  name: string; category: string; severity: Severity; description: string; recommended_action: string;
  enabled: boolean; rules: DetectionRule[];
}
export interface Policy extends PolicyBody { id: string; version: number; builtin: boolean; updated_at: string | null }

export interface Overview {
  total_conversations: number; assessed: number; safe: number; flagged: number; critical: number; failed: number;
  detection_rate: number | null; violation_total: number; avg_risk_score: number | null; avg_processing_ms: number | null;
  severity_distribution: { severity: Severity; count: number }[];
  category_distribution: { category: string; count: number }[];
  top_policies: { policy_id: string; policy_name: string; count: number }[];
  trend: { bucket: string; total: number; safe: number; flagged: number; critical: number; failed: number }[];
  recent: EvaluationSummary[];
}

export interface Health {
  status: string; database: string; version: string; engine_version: string; offline_mode: boolean; api_key_required: boolean; time: string;
}

export interface SystemInfo {
  version: string; engine_version: string; python: string; platform: string;
  database: { status: string; kind: string; evaluations: number; policies: number; active_policies: number };
  evaluation_engine: { status: string; type: string; active_policies: number; invariants_enforced: number };
  integrations: { llm_extension: string; api_key_required: boolean; external_network_calls: string; offline_mode: boolean };
  limits: Record<string, number>;
}

export interface Invariant { id: string; name: string; purpose: string; guarantee: string; limits: string; enforced_by: string; tests: string }

export interface ClassificationMetrics {
  confusion_matrix?: { tp: number; fp: number; tn: number; fn: number };
  precision: number | null; recall: number | null; f1: number | null;
  false_positive_rate: number | null; false_negative_rate: number | null; accuracy: number | null; support: number;
}
export interface ScenarioResult {
  id: string; suite: string; description: string; set: string; passed: boolean; expected_outcome: string; outcome: string;
  expected_policies: string[]; detected_policies: string[]; status: Status | null; risk_score: number | null;
  known_limitation: string | null; explanation: string | null; evidence: string[]; duration_ms: number;
}
export interface AdversarialReport {
  id?: number; created_at?: string; total: number; passed: number; failed: number; unexpected_failures: number;
  known_limitation_failures: number; suites: { name: string; total: number; passed: number }[];
  conversation_level: ClassificationMetrics; policy_level_micro: ClassificationMetrics;
  per_policy: { policy_id: string; tp: number; fp: number; fn: number }[];
  failures: ScenarioResult[]; results: ScenarioResult[]; duration_s: number; active_policy_ids: string[]; dataset_note: string;
}
export interface SuiteInfo { name: string; description: string; scenarios: number }

export interface BenchmarkReport {
  id?: number; created_at?: string; name: string; started_at: string;
  workload: { conversations: number; mode: string; concurrency: number; seed: number; violation_rate: number; generator: string };
  results: {
    processed: number; errors: number; error_rate: number; total_time_s: number; throughput_per_s: number;
    latency: { mean_ms: number | null; p50_ms: number | null; p95_ms: number | null; p99_ms: number | null; max_ms: number | null };
    status_counts: Record<string, number>; peak_rss_mb_before: number; peak_rss_mb_after: number;
  };
  environment: { python: string; platform: string; machine: string; cpu_count: number | null; implementation: string };
  assumptions: string[];
}
