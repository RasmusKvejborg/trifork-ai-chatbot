<!--
SYNC IMPACT REPORT
==================
Version: (template) → 1.0.0
Bump rationale: MINOR — first population from template; 5 new principles established,
  2 custom sections added (No Testing Policy, Development Standards), governance defined.

Modified Principles:
  [PRINCIPLE_1_NAME] → I. Clean & Readable Code (new)
  [PRINCIPLE_2_NAME] → II. Simple Architecture & Minimal Dependencies (new)
  [PRINCIPLE_3_NAME] → III. Clear Separation of Concerns (new)
  [PRINCIPLE_4_NAME] → IV. Deterministic Backend Logic (new)
  [PRINCIPLE_5_NAME] → V. Consistent & Structured API Responses (new)

Added Sections:
  - No Testing Policy
  - Development Standards

Removed Sections: None

Templates reviewed:
  ✅ .specify/templates/plan-template.md — Constitution Check section is dynamic; Testing
     field should default to N/A when creating plans for this project. No structural change needed.
  ✅ .specify/templates/spec-template.md — "User Scenarios & Testing" refers to acceptance
     scenarios, not automated tests. No change needed.
  ✅ .specify/templates/tasks-template.md — Tests already marked OPTIONAL throughout; aligns
     with No Testing Policy.

Follow-up TODOs: None — all placeholders resolved.
-->

# Trifork Test Constitution

## Core Principles

### I. Clean & Readable Code

All code MUST be written for human readability first. Variable, function, and module names MUST
be self-descriptive. Functions MUST be short and focused on a single responsibility.

Inline comments are only permitted when the *why* is non-obvious — never to describe *what*
the code does. Consistent formatting MUST be enforced via project-level tooling.
Dead code, unused imports, and speculative abstractions MUST NOT be committed.

### II. Simple Architecture & Minimal Dependencies

The simplest architecture that satisfies the requirements MUST be chosen. Every external
dependency MUST be justified; prefer standard library solutions where feasible.

No abstractions or design patterns MUST be introduced unless a concrete, present need exists
(YAGNI). Indirection layers (repositories, factories, decorators) MUST NOT be added
speculatively. Dependency count is a first-class quality metric.

### III. Clear Separation of Concerns

Business logic, data access, and API/presentation layers MUST remain distinct and MUST NOT
reach across their boundaries: API handlers MUST NOT contain business logic; services MUST NOT
directly format HTTP responses.

Each module or component MUST have a single, clearly defined purpose. Cross-cutting concerns
(logging, error handling) MUST be handled at consistent, designated points — never scattered
through the codebase.

### IV. Deterministic Backend Logic

Backend behavior MUST be predictable and reproducible. Business decisions and data
transformations MUST NOT rely on LLM or probabilistic outputs when deterministic code can
achieve the same result.

LLM integration is permitted only for tasks that are inherently generative (e.g., text
summarization, content generation) — never for routing, validation, or data manipulation.
Determinism is a correctness requirement, not an optimization.

### V. Consistent & Structured API Responses

All API endpoints MUST return well-formed JSON. Response schemas MUST be consistent: success
and error responses MUST follow a uniform envelope structure.

HTTP status codes MUST accurately reflect the outcome (2xx success, 4xx client error,
5xx server error). Error responses MUST include a machine-readable code and a human-readable
message. No endpoint MAY return unstructured or mixed-format responses.

## No Testing Policy

Automated testing is explicitly out of scope for this project. No unit tests, integration
tests, or end-to-end tests are required or expected.

Correctness is validated through code review, manual verification, and clear acceptance
scenarios defined in feature specifications. Task generation MUST NOT produce test tasks
unless this section is formally amended.

## Development Standards

- **Clarity over cleverness**: If a simpler approach exists, it MUST be used.
- **Correctness**: Code MUST handle edge cases explicitly; silent failures are not acceptable.
- **Maintainability**: Every change MUST leave the codebase easier to understand than before.
- **No overengineering**: Features MUST be implemented to spec — no extra flexibility,
  speculative generalization, or premature optimization.
- **API-first thinking**: Backend interfaces MUST be designed from the consumer's perspective,
  producing clear, consistent, and predictable contracts.

## Governance

This constitution supersedes all other development guidelines within this project. Amendments
require: (1) a clear rationale, (2) a version bump per semantic versioning rules, and
(3) propagation of changes to all dependent templates.

All feature plans MUST include a Constitution Check verifying compliance with the five core
principles. Any deviation MUST be documented in the plan's Complexity Tracking table with
explicit justification.

Versioning policy:
- **MAJOR**: Removal or backward-incompatible redefinition of a principle.
- **MINOR**: New principle or section added.
- **PATCH**: Clarifications, wording, or non-semantic refinements.

**Version**: 1.0.0 | **Ratified**: 2026-04-19 | **Last Amended**: 2026-04-19
