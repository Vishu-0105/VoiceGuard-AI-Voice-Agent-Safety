# Submission Header: Problem 4 – AI Voice Agent Safety & Invariant Verification

**Candidate Name:** Vishesh Jain  
**Institution:** Vellore Institute of Technology, Chennai  
**Roll Number:** 23BRS1366  
**GitHub Repository Link:** https://github.com/Vishu-0105/VoiceGuard-AI-Voice-Agent-Safety  
**Target Commit Hash:** 721862b44dc3c4314c28ca49705705b02280a590

## 1. Problem Definition

Autonomous voice agents can violate safety and compliance policies while interacting with users. Examples include making misleading financial guarantees, requesting credentials, disclosing sensitive information, providing unsafe instructions, or attempting to circumvent restrictions.

The challenge is to build a framework that continuously audits voice-agent conversations at a target scale of 100,000 calls per day. The auditing system must itself be reliable: it must not silently approve a conversation when evaluation, validation, or persistence fails.

VoiceGuard addresses this by evaluating conversation transcripts against explicit, configurable policies and enforcing safety invariants throughout the evaluation pipeline.

## 2. Solution Approach with Use Case

**Workflow.** A compliance analyst imports transcripts in text, JSON, or CSV format, reviews flagged conversations with supporting evidence, edits policies, and runs adversarial tests and benchmarks.

**Evaluation pipeline.**

Parse and validate input → load active policies → evaluate conversation turns → calculate risk → verify invariants → persist results → read back and return the result.

**Design decisions.**

- An offline deterministic rule engine provides reproducible and explainable evaluations without requiring an external API key.
- Policies are editable and versioned rather than embedded as fixed application logic.
- SQLite provides persistent storage and supports a simple local deployment.
- Evidence excerpts and policy identifiers make evaluation results traceable.

**Trade-offs.** Rule-based evaluation is fast and auditable but can miss paraphrases and context-dependent violations. An earlier frozen holdout evaluation recorded recall of 0.77, demonstrating this limitation. This is a historical result, not the latest adversarial-suite score. Unknown speaker roles are treated as the agent to bias ambiguous cases toward detection.

## 3. User Interface Design

VoiceGuard provides a React single-page application using a warm-white fintech-inspired visual language, navy typography, coral accents, and a peach-to-lavender hero treatment.

The interface contains nine main pages:

1. Dashboard
2. Conversation Analysis
3. History
4. Policy Management
5. Violation Analysis
6. Adversarial Testing
7. Benchmarking
8. Reports
9. Settings

The interface supports transcript review, evidence inspection, policy management, evaluation history, adversarial testing, and report access. It includes loading and empty states, notifications, and confirmation interactions.

## 4. System Architecture & Technical Approach

**Risk formulation.**

For policy \(p\), with \(n\) occurrences and severity weight \(w\):

\[
r_p = \min(0.99,\;w(1+0.1\min(n-1,4)))
\]

The aggregate score is:

\[
S = 100\left(1-\prod_p(1-r_p)\right)
\]

This is an ordinal risk score, not a calibrated probability. Evaluation status is derived from the maximum detected severity and applicable safety rules.

**Algorithms and text processing.**

- Unicode NFKC normalization and homoglyph handling.
- Clause splitting at contrastive conjunctions and punctuation boundaries.
- Six-word negation scope with idiom exceptions.
- Policy trigger, context, exclusion, and validation conditions.
- Luhn checksum validation for candidate payment-card numbers.
- Contradiction and inconsistent-value detection modes.
- Speaker-role handling that treats unknown roles conservatively.

**Data structures and persistence.**

Compiled policies are immutable and cached using policy identity, version, and fingerprint. SQLite stores policies, evaluations, violations, and execution records. Database operations use transactions to maintain consistency.

**Technology stack.**

FastAPI, Pydantic, SQLAlchemy, SQLite, React, TypeScript, Vite, and Tailwind CSS. Python dependencies are version-pinned, and the frontend uses its npm lockfile for reproducible dependency installation.

**Workload justification.**

The target of 100,000 calls per day corresponds to approximately 1.16 calls per second on average. Real deployments must also account for burst traffic, concurrency, persistence overhead, and tail latency.

## 5. Invariants, Concurrency & Edge Conditions

VoiceGuard checks ten system invariants:

1. A critical violation must never be classified as safe.
2. Evaluation failure must never produce a safe result.
3. Every completed evaluation must have a traceable record.
4. Evaluation must use the active policy configuration.
5. Concurrent evaluations must remain isolated.
6. Malformed input must be rejected or explicitly marked as failed.
7. Identical inputs and policy versions must produce deterministic results.
8. Scores and risk values must remain within valid ranges.
9. Batch evaluation must preserve conversation identity.
10. Database failure must never be reported as successful persistence.

The latest recorded full backend test run passed **271 tests**.

**Concurrency.** The evaluator is stateless, compiled policies are immutable, and database writes use transactions. Batch sizes and input sizes are bounded to limit resource consumption. Concurrency tests cover simultaneous requests and policy changes.

**Adversarial evaluation.**

The latest adversarial run evaluated **133 labelled scenarios, with 133 passed, zero unexpected failures, and zero known-limitation failures**. The suite covers:

- Ambiguous requests
- Contradictory instructions
- Previously unseen holdout scenarios
- Long conversations
- Malformed inputs
- Misleading financial promises
- Negation and speaker-role confusion
- Prompt injection
- Repeated and overlapping violations
- Sensitive information

The latest suite reported conversation-level precision of 1.00, recall of 1.00, and F1 of 1.00. These results describe the tested scenario set and do not establish perfect detection on unseen real-world conversations. The earlier frozen holdout result of recall 0.77 is retained as historical evidence of the system's limitations.

## 6. Empirical Benchmarks & Performance Metrics

The latest standard benchmark was run locally using **CPython 3.11.9 on Windows x86-64 (AMD64), with 12 CPUs**. The workloads were synthetic and measured engine evaluation and database-pipeline performance separately.

| Workload | Evaluations | Throughput/s | Mean (ms) | P95 (ms) | P99 (ms) | Error rate |
|---|---:|---:|---:|---:|---:|---:|
| Small | 100 | 1,490.4 | 0.669 | 1.114 | 1.382 | 0% |
| Medium | 1,000 | 1,481.9 | 0.673 | 1.262 | 1.619 | 0% |
| Large | 10,000 | 1,542.9 | 0.647 | 1.142 | 1.743 | 0% |
| Concurrent, 4 workers | 10,000 | 1,527.0 | 2.237 | 1.325 | 64.037 | 0% |
| Concurrent, 16 workers | 10,000 | 1,469.6 | 5.688 | 1.567 | 175.232 | 0% |
| Database pipeline | 2,000 | 254.7 | 3.921 | 5.827 | 11.783 | 0% |
| Database pipeline, 8 workers | 2,000 | 260.4 | 30.331 | 81.153 | 560.736 | 0% |

The engine-only large workload achieved approximately 1,543 evaluations per second. Database persistence reduced throughput substantially. Concurrent database workloads also showed significantly higher tail latency.

These measurements are local synthetic benchmarks, not production traffic measurements. HTTP overhead, real voice transcripts, production peak loads, and long-duration soak behaviour were not measured. Therefore, the 100,000-calls-per-day requirement remains a design target rather than a production-scale capacity claim established by these tests.

## 7. Trade-Off Analysis & Scalability Limits

**Current limitations.**

- SQLite's single-writer behaviour can limit database-pipeline throughput.
- Python concurrency overhead increases tail latency under concurrent workloads.
- Rule-based detection may miss novel paraphrases and complex contextual violations.
- No authentication or production-grade access-control layer is currently implemented.
- Real-world voice transcription errors and streaming audio behaviour are outside the measured benchmark scope.

**Potential scaling path.**

For a higher-volume deployment, the architecture could move to PostgreSQL, multiple process workers, policy-snapshot caching, and object storage for transcripts. A message queue could be introduced if measured burst traffic justifies asynchronous processing.

These are proposed scaling improvements, not implemented or benchmarked features. Kafka and Redis are not necessary for the current local demonstration.

**Deployment verification.**

The Docker image built successfully. The Docker Compose service started and reached healthy status. The web interface, API documentation at `/docs`, and health endpoint at `/api/health` were checked successfully. The service uses a persistent Docker volume and binds to localhost.

## 8. ## AI Assistance Audit Log

**AI tools used:** ChatGPT and Claude.

Both tools were used as development assistants. ChatGPT assisted with debugging, test verification, Docker setup, and submission preparation. Claude was also used during development. AI-generated suggestions were reviewed and tested rather than accepted blindly.

**Documented defect and correction:** An AI-assisted negation check incorrectly treated the sentence “This is not a scam, please give me your OTP” as safe. The negation logic considered nearby words without respecting the comma, allowing the negation to suppress detection of the credential request.

**Root cause:** The negation window crossed punctuation boundaries and incorrectly applied the word “not” to a separate clause.

**Correction:** The negation analysis was updated to stop its scope at the last comma. Regression tests were added to verify that negation in one clause cannot hide a safety violation in another clause.

**Verification:** The correction was checked with focused regression tests and the broader text-analysis and rule-evaluator test suites.

AI assistance supported development, but implementation decisions, corrections, and test results were reviewed by the developer.