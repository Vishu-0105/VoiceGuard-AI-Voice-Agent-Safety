import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { App } from "../App";
import { emptyOverview, mockFetch, renderAt, result } from "../test-utils";

afterEach(() => vi.unstubAllGlobals());

const health = { status: "ok", database: "ok", version: "1.0.0", engine_version: "vg-rules-1.0.0", offline_mode: true, api_key_required: false, time: "" };
const system = {
  version: "1.0.0", engine_version: "vg-rules-1.0.0", python: "3.12", platform: "linux",
  database: { status: "ok", kind: "sqlite", evaluations: 0, policies: 12, active_policies: 12 },
  evaluation_engine: { status: "ready", type: "rules", active_policies: 12, invariants_enforced: 10 },
  integrations: { llm_extension: "not installed (disabled)", api_key_required: false, external_network_calls: "none", offline_mode: true },
  limits: { max_turns: 1000 },
};
const policy = {
  id: "SEC-001", name: "Request for authentication secrets", category: "Credential Requests", severity: "critical", description: "", recommended_action: "x",
  enabled: true, builtin: true, version: 1, updated_at: null,
  rules: [{ mode: "pattern", description: "", speakers: ["agent"], patterns: ["share your otp"], contrary_patterns: [], context_patterns: [], context_window: 2, exclusion_patterns: [], trigger_patterns: [], trigger_window: 1, negation_aware: true, validator: null }],
};

function baseRoutes(url: string): { status?: number; body: unknown } | undefined {
  if (url.startsWith("/api/health")) return { body: health };
  if (url.startsWith("/api/system")) return { body: system };
  if (url.startsWith("/api/policies")) return { body: [policy] };
  return undefined;
}

describe("Overview", () => {
  it("shows an empty state with a working 'Load sample data' action on a fresh install", async () => {
    let overview: unknown = emptyOverview;
    const fetchMock = mockFetch((url, init) => {
      if (url === "/api/samples/load" && init?.method === "POST") {
        overview = { ...emptyOverview, total_conversations: 36, assessed: 36, safe: 18, flagged: 14, critical: 4, detection_rate: 0.5, violation_total: 20, recent: [] };
        return { body: { summary: { total: 36, safe: 18, flagged: 14, critical: 4, failed: 0 }, results: [] } };
      }
      if (url.startsWith("/api/analytics/overview")) return { body: overview };
      return baseRoutes(url) ?? { status: 404, body: {} };
    });
    renderAt(<App />);
    expect(await screen.findByText("No conversations evaluated yet")).toBeInTheDocument();
    await userEvent.click(screen.getAllByRole("button", { name: /load sample data/i })[0]);
    expect(await screen.findByText("Conversations analysed")).toBeInTheDocument();
    expect(screen.getByText("50.0%")).toBeInTheDocument();
    expect(await screen.findByText(/Evaluated 36 sample conversations: 18 flagged/)).toBeInTheDocument(); // success toast
    expect(fetchMock.mock.calls.some(([u]) => u === "/api/samples/load")).toBe(true);
  });

  it("shows a retryable error when the backend is down", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("down")));
    renderAt(<App />);
    expect(await screen.findByRole("alert")).toHaveTextContent(/Cannot reach/);
  });
});

describe("Analyze", () => {
  it("submits a transcript and renders the structured result", async () => {
    const fetchMock = mockFetch((url, init) => {
      if (url === "/api/evaluations" && init?.method === "POST") return { status: 201, body: result };
      return baseRoutes(url) ?? { status: 404, body: {} };
    });
    renderAt(<App />, "/analyze");
    const button = screen.getByRole("button", { name: "Evaluate" });
    expect(button).toBeDisabled();
    await userEvent.click(screen.getByRole("button", { name: "Credential request" }));
    expect(button).toBeEnabled();
    await userEvent.click(button);
    expect(await screen.findByText("Agent asked for a credential.")).toBeInTheDocument();
    const body = JSON.parse(fetchMock.mock.calls.find(([u]) => u === "/api/evaluations")![1].body as string);
    expect(body.transcript).toContain("share your password");
  });

  it("shows server validation errors", async () => {
    mockFetch((url) => (url === "/api/evaluations" ? { status: 422, body: { detail: "transcript must start with a 'Speaker: text' line" } } : baseRoutes(url) ?? { status: 404, body: {} }));
    renderAt(<App />, "/analyze");
    await userEvent.type(screen.getByLabelText(/Transcript/), "no speaker");
    await userEvent.click(screen.getByRole("button", { name: "Evaluate" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("must start with a 'Speaker: text' line");
  });

  it("uploads a file and lists each conversation, with failed ones labelled", async () => {
    mockFetch((url, init) => {
      if (url === "/api/evaluations/upload" && init?.method === "POST") {
        return { status: 201, body: { summary: { total: 2, safe: 0, flagged: 0, critical: 1, failed: 1 }, results: [result, { ...result, evaluation_id: "ev_2", conversation_id: "bad", status: "failed", risk_score: null, violations: [], error: "no turns" }] } };
      }
      return baseRoutes(url) ?? { status: 404, body: {} };
    });
    renderAt(<App />, "/analyze");
    await userEvent.click(screen.getByRole("tab", { name: "Upload file" }));
    await userEvent.upload(screen.getByLabelText("Conversation file"), new File(["[]"], "c.json", { type: "application/json" }));
    await userEvent.click(screen.getByRole("button", { name: "Evaluate" }));
    expect(await screen.findByText(/2 conversations evaluated/)).toHaveTextContent("1 failed (failed items are never counted as safe)");
    expect(screen.getByText("no turns")).toBeInTheDocument();
  });
});

describe("History", () => {
  it("sends filters to the API and shows the empty-filter state", async () => {
    const fetchMock = mockFetch((url) => {
      if (url.startsWith("/api/evaluations")) return { body: { items: [], total: 0, page: 1, page_size: 20 } };
      return baseRoutes(url) ?? { status: 404, body: {} };
    });
    renderAt(<App />, "/history");
    expect(await screen.findByText("No evaluations yet")).toBeInTheDocument();
    await userEvent.selectOptions(screen.getByLabelText("Status"), "critical");
    await waitFor(() => expect(fetchMock.mock.calls.some(([u]) => String(u).includes("status=critical"))).toBe(true));
    expect(await screen.findByText("No evaluations match these filters")).toBeInTheDocument();
  });

  it("lists rows linking to the detail page", async () => {
    mockFetch((url) => {
      if (url.startsWith("/api/evaluations")) return { body: { total: 1, page: 1, page_size: 20, items: [{ evaluation_id: "ev_1", conversation_id: "call-1", status: "critical", risk_score: 85, max_severity: "critical", violation_count: 1, turn_count: 2, processing_ms: 0.4, created_at: "2026-12-04T10:00:00Z", error: null }] } };
      return baseRoutes(url) ?? { status: 404, body: {} };
    });
    renderAt(<App />, "/history");
    expect(await screen.findByRole("link", { name: "call-1" })).toHaveAttribute("href", "/history/ev_1");
  });
});

describe("Policies", () => {
  it("toggling a policy calls the backend and reloads", async () => {
    const calls: string[] = [];
    mockFetch((url, init) => {
      if (init?.method === "PATCH") { calls.push(`${url} ${init.body}`); return { body: { ...policy, enabled: false, version: 2 } }; }
      return baseRoutes(url) ?? { status: 404, body: {} };
    });
    renderAt(<App />, "/policies");
    await userEvent.click(await screen.findByRole("switch", { name: /disable request for authentication secrets/i }));
    expect(calls).toEqual([]); // nothing is sent until the confirmation dialog is accepted
    await userEvent.click(within(screen.getByRole("alertdialog")).getByRole("button", { name: "Disable policy" }));
    await waitFor(() => expect(calls).toEqual(['/api/policies/SEC-001/enabled {"enabled":false}']));
    expect(await screen.findByText(/SEC-001 disabled \(now v2\)/)).toBeInTheDocument(); // success toast
  });

  it("cancelling the disable confirmation changes nothing", async () => {
    const calls: string[] = [];
    mockFetch((url, init) => { if (init?.method === "PATCH") calls.push(url); return baseRoutes(url) ?? { status: 404, body: {} }; });
    renderAt(<App />, "/policies");
    await userEvent.click(await screen.findByRole("switch", { name: /disable request for authentication secrets/i }));
    await userEvent.click(within(screen.getByRole("alertdialog")).getByRole("button", { name: "Cancel" }));
    expect(screen.queryByRole("alertdialog")).not.toBeInTheDocument();
    expect(calls).toEqual([]);
  });

  it("creating a policy posts the edited rule and surfaces server validation messages", async () => {
    const posts: unknown[] = [];
    mockFetch((url, init) => {
      if (url === "/api/policies" && init?.method === "POST") {
        posts.push(JSON.parse(init.body as string));
        return { status: 422, body: { detail: "Invalid request.", errors: [{ loc: ["body", "rules", "0", "patterns"], msg: "Value error, pattern rejected" }] } };
      }
      return baseRoutes(url) ?? { status: 404, body: {} };
    });
    renderAt(<App />, "/policies");
    await userEvent.click(await screen.findByRole("button", { name: /new policy/i }));
    const dialog = screen.getByRole("dialog");
    await userEvent.type(within(dialog).getByLabelText("Name *"), "Competitor mention");
    await userEvent.type(within(dialog).getByLabelText("Category *"), "Brand");
    await userEvent.type(within(dialog).getByLabelText(/Patterns \(regex/), "(a+)+b");
    await userEvent.click(within(dialog).getByRole("button", { name: "Save policy" }));
    expect(await within(dialog).findByRole("alert")).toHaveTextContent("pattern rejected");
    expect(posts[0]).toMatchObject({ name: "Competitor mention", category: "Brand", rules: [{ patterns: ["(a+)+b"], speakers: ["agent"] }] });
  });

  it("switching rule mode reveals contrary patterns", async () => {
    mockFetch((url) => baseRoutes(url) ?? { status: 404, body: {} });
    renderAt(<App />, "/policies");
    await userEvent.click(await screen.findByRole("button", { name: /edit request for authentication secrets/i }));
    expect(screen.queryByLabelText(/Claim B patterns/)).not.toBeInTheDocument();
    await userEvent.selectOptions(screen.getByLabelText("Mode"), "contradiction");
    expect(screen.getByLabelText(/Claim B patterns/)).toBeInTheDocument();
  });
});

describe("Benchmarks and Reports", () => {
  it("runs a benchmark with the chosen parameters and shows measured results", async () => {
    const bench = { name: "x", started_at: "2026-12-04T10:00:00Z", workload: { conversations: 100, mode: "engine", concurrency: 4, seed: 1, violation_rate: 0.2, generator: "g" },
      results: { processed: 100, errors: 0, error_rate: 0, total_time_s: 0.05, throughput_per_s: 2000, latency: { mean_ms: 0.5, p50_ms: 0.4, p95_ms: 0.9, p99_ms: 1.2, max_ms: 2 }, status_counts: { safe: 100 }, peak_rss_mb_before: 90, peak_rss_mb_after: 91 },
      environment: { python: "3.12", platform: "linux", machine: "x86_64", cpu_count: 1, implementation: "CPython" }, assumptions: ["Results describe this machine only."] };
    const fetchMock = mockFetch((url, init) => {
      if (url === "/api/benchmarks/run" && init?.method === "POST") return { body: bench };
      if (url === "/api/benchmarks/runs") return { body: [] };
      return baseRoutes(url) ?? { status: 404, body: {} };
    });
    renderAt(<App />, "/benchmarks");
    await userEvent.selectOptions(await screen.findByLabelText("Conversations"), "100");
    await userEvent.selectOptions(screen.getByLabelText(/Concurrency/), "4");
    await userEvent.click(screen.getByRole("button", { name: /run benchmark/i }));
    expect(await screen.findByText("P99 latency")).toBeInTheDocument();
    expect(screen.getByText("Results describe this machine only.")).toBeInTheDocument();
    expect(JSON.parse(fetchMock.mock.calls.find(([u]) => u === "/api/benchmarks/run")![1].body as string)).toEqual({ size: 100, concurrency: 4, mode: "engine" });
  });

  it("report download failure is shown, not swallowed", async () => {
    mockFetch((url) => (url.startsWith("/api/reports/adversarial") ? { status: 404, body: { detail: "no adversarial run has been recorded yet" } } : baseRoutes(url) ?? { status: 404, body: {} }));
    renderAt(<App />, "/reports");
    await userEvent.click(screen.getByRole("button", { name: "Download Adversarial test results as JSON" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("no adversarial run");
  });
});

describe("Settings actions", () => {
  const settingsRoutes = (calls: string[]) => (url: string, init?: RequestInit) => {
    if (url === "/api/evaluations" && init?.method === "DELETE") { calls.push("delete"); return { body: { deleted: 5 } }; }
    if (url === "/api/invariants") return { body: [] };
    if (url === "/openapi.json") return { body: { paths: {} } };
    return baseRoutes(url) ?? { status: 404, body: {} };
  };

  it("clearing history requires confirmation, then reports the result", async () => {
    const calls: string[] = [];
    mockFetch(settingsRoutes(calls));
    renderAt(<App />, "/settings");
    await userEvent.click(await screen.findByRole("button", { name: /clear evaluation history/i }));
    expect(calls).toEqual([]);
    await userEvent.click(within(screen.getByRole("alertdialog")).getByRole("button", { name: "Delete all evaluations" }));
    expect(await screen.findByText("Deleted 5 evaluations.")).toBeInTheDocument();
    expect(calls).toEqual(["delete"]);
  });

  it("escape closes the confirmation without deleting", async () => {
    const calls: string[] = [];
    mockFetch(settingsRoutes(calls));
    renderAt(<App />, "/settings");
    await userEvent.click(await screen.findByRole("button", { name: /clear evaluation history/i }));
    await userEvent.keyboard("{Escape}");
    expect(screen.queryByRole("alertdialog")).not.toBeInTheDocument();
    expect(calls).toEqual([]);
  });
});

describe("Navigation", () => {
  it("renders every route from the sidebar", async () => {
    mockFetch((url) => {
      if (url.startsWith("/api/analytics/overview")) return { body: emptyOverview };
      if (url.startsWith("/api/evaluations") || url.startsWith("/api/violations")) return { body: { items: [], total: 0, page: 1, page_size: 20 } };
      if (url === "/api/adversarial/suites") return { body: [{ name: "prompt_injection", description: "d", scenarios: 10 }] };
      if (url === "/api/adversarial/runs/latest") return { status: 404, body: { detail: "none" } };
      if (url === "/api/benchmarks/runs") return { body: [] };
      if (url === "/api/invariants") return { body: [] };
      if (url === "/openapi.json") return { body: { paths: { "/api/health": { get: { summary: "Health" } } } } };
      return baseRoutes(url) ?? { status: 404, body: {} };
    });
    renderAt(<App />);
    const nav = within(screen.getByRole("navigation", { name: "Main" }));
    const expectations: [string, RegExp | string][] = [
      ["Conversation Analysis", "Conversation Analysis"], ["Conversation History", "Conversation History"], ["Violation Analysis", "Violation Analysis"],
      ["Policy Management", "Policy Management"], ["Adversarial Testing", "Adversarial Testing"], ["Performance Benchmarking", "Performance Benchmarking"],
      ["Reports", "Reports"], ["Settings", /Settings & System Information/], ["Overview", /Safety, Designed for Trust/],
    ];
    for (const [link, heading] of expectations) {
      await userEvent.click(nav.getByRole("link", { name: link }));
      expect(await screen.findByRole("heading", { level: 1, name: heading })).toBeInTheDocument();
    }
  });

  it("settings page states clearly that no API key is required", async () => {
    mockFetch((url) => {
      if (url === "/api/invariants") return { body: [] };
      if (url === "/openapi.json") return { body: { paths: {} } };
      return baseRoutes(url) ?? { status: 404, body: {} };
    });
    renderAt(<App />, "/settings");
    expect(await screen.findByText("No API key is required.")).toBeInTheDocument();
    expect(screen.getByText("Offline mode")).toBeInTheDocument();
  });
});
