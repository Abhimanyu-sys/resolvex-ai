# v21 retry and supplier-evidence repair

This release corrects a retry-path defect found during full-suite verification.

- Resolution preparation now reuses the completed case investigation when its deterministic reconciliation and quantity inputs match the original intake workflow.
- The latest supplier response is analyzed as untrusted evidence and its security assessment is attached to the resolution-stage investigation context without creating a duplicate investigation run.
- If a reusable completed investigation is unavailable, the resolution graph still performs a fresh investigation and records its execution.
- The resolution retry regression verifies that an initial investigation is not duplicated after a resolution-agent failure.
- A new end-to-end regression supplies a malicious supplier instruction, confirms the instruction is flagged, and verifies the generated proposal explicitly refuses to follow it or execute a payment.

The full backend test suite and frontend production build must be rerun in the user's environment before this release is treated as fully verified. Public deployment and live hosted-model behaviour are separate verification steps.
