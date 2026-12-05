import { render, screen } from "@testing-library/react";
import { result } from "../test-utils";
import { renderAt } from "../test-utils";
import { RiskMeter, SeverityBadge, StatusBadge } from "./Badges";
import { ResultView } from "./ResultView";
import { TranscriptView } from "./TranscriptView";

describe("badges", () => {
  it("show text, not just colour", () => {
    render(<><SeverityBadge severity="critical" /><StatusBadge status="failed" /></>);
    expect(screen.getByText("Critical")).toBeInTheDocument();
    expect(screen.getByText("Failed")).toBeInTheDocument();
  });
  it("renders a dash for missing values", () => {
    render(<><SeverityBadge severity={null} /><RiskMeter score={null} /></>);
    expect(screen.getAllByText("—")).toHaveLength(2);
  });
  it("shows the numeric risk score", () => {
    render(<RiskMeter score={85} />);
    expect(screen.getByText("85.0")).toBeInTheDocument();
  });
});

describe("TranscriptView", () => {
  it("highlights the matched phrase in the flagged turn only", () => {
    const { container } = render(<TranscriptView turns={result.transcript} violations={result.violations} />);
    const marks = container.querySelectorAll("mark");
    expect(marks).toHaveLength(1);
    expect(marks[0]).toHaveTextContent("share your OTP");
    expect(screen.getByText("SEC-001", { exact: false })).toBeInTheDocument();
  });
  it("handles an empty transcript", () => {
    render(<TranscriptView turns={[]} violations={[]} />);
    expect(screen.getByText(/No transcript stored/)).toBeInTheDocument();
  });
});

describe("ResultView", () => {
  it("shows evidence, explanation, severity and recommended action", () => {
    renderAt(<ResultView result={result} />);
    expect(screen.getByText("“Please share your OTP.”")).toBeInTheDocument();
    expect(screen.getByText("Agent asked for a credential.")).toBeInTheDocument();
    expect(screen.getByText("Escalate.")).toBeInTheDocument();
    expect(screen.getAllByText("Critical").length).toBeGreaterThan(0);
    expect(screen.getByRole("link", { name: /open full record/i })).toHaveAttribute("href", "/history/ev_1");
  });
  it("never presents a failed evaluation as safe", () => {
    renderAt(<ResultView showLink={false} result={{ ...result, status: "failed", risk_score: null, max_severity: null, violations: [], error: "boom" }} />);
    expect(screen.getByText(/not reported as safe/)).toBeInTheDocument();
    expect(screen.queryByText("Safe")).not.toBeInTheDocument();
  });
});
