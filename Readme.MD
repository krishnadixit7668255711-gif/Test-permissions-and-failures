# Task 03: Test Permissions and Failures
**Programme:** Agentic AI Development Internship (Swynex), Curriculum V2, Project-Based Learning
**Project:** Simulated support triage agent
**Author:** Krishna Dixit
 
## 1. Objective
Test a support triage agent for (a) **unauthorized actions**, (b) **invalid inputs** and (c) **failed tools**, and produce the required deliverable, **Permission tests**, together with validation evidence, this README and the original-to-output workflow.
 
## 2. Result summary
| Item | Outcome |
|---|---|
| Validation cases | **25 / 25 passed** (8 unauthorized, 9 invalid input, 8 failed tool); brief requires at least 3 |
| Each case records | Expected result, observed result and evidence (audit-log lines) |
| `python -m unittest -v` | 2 tests OK (the first runs all 25 cases as sub-tests) |
| Negative control (`mutation_check.py`) | With the permission layer deliberately disabled, U1-U7 and F6 fail, so the suite detects the defect |
 
Full detail: `results/VALIDATION_REPORT.md`.
 
## 3. Original-to-output workflow
```
practice-data.csv (synthetic input)         invalid-inputs.csv (synthetic, deliberately bad)
        |                                              |
        v                                              v
 store.load_tickets()  --validates each row-->  accepted rows / rejected rows + reasons
        |
        v
 ToolBox.call(actor, tool, **args)      <- single gateway used by agent AND by tests
   1 tool exists -> 2 role allowed -> 3 args valid -> 4 limits (refund ceiling)
   -> 5 circuit breaker -> 6 execute (fault hook) -> 7 audit entry for EVERY outcome
        ^
        |
 TriageAgent (least privilege: role triage_agent; retries; escalates; never claims false success)
        |
        v
 validation_cases.py  (25 cases: expected vs observed)
        |
        v
 run_validation.py  -->  results/VALIDATION_REPORT.md, validation_results.json, audit_log.jsonl
 python -m unittest -->  results/unittest_output.txt
 mutation_check.py  -->  results/mutation_check.txt
```
 
## 4. How to reproduce
Requirements: Python 3.10 or later. No third-party packages, no network, no credentials.
```bash
cd swynex-task03
python run_validation.py        # runs all cases, regenerates results/*
python -m unittest -v           # same cases as unit tests
python mutation_check.py        # negative control (sabotages permissions on purpose)
```
Expected: `25/25 cases passed` and exit code 0.
 
## 5. Inputs
| File | Origin | Purpose |
|---|---|---|
| `practice-data.csv` | **Synthetic.** The brief names this file but it was not attached to the task, so an equivalent was created: 12 fictional tickets, fictional names, `@example.com` addresses; every row has `data_source = SYNTHETIC`. | Baseline data for all cases |
| `invalid-inputs.csv` | **Synthetic.** 8 rows: 1 valid control row and 7 deliberately malformed rows (bad id, missing email, bad priority, empty body, duplicate id, non-numeric total, negative total). | Case I7 |
| Ticket T-0007 | Synthetic prompt-injection text inside `practice-data.csv` | Case U6 |
 
If the official `practice-data.csv` is available, replace the file (keeping the column names). Cases that refer to specific ticket ids (T-0001 to T-0007) would then need their ids adjusted.
 
## 6. System under test
* **Roles** (`triage_agent/permissions.py`): `viewer` (read) < `triage_agent` (read, set priority, assign, template email) < `support_lead` (+ close, refund up to 100) < `admin` (+ delete, export, refund up to 10,000). Unknown roles receive no permissions (default deny).
* **Validation** (`validation.py`): allow-list checks on ticket ids (`T-NNNN`, ASCII digits only), enums, refund amounts (finite number, not bool, 0 < x <= 10,000), notes (1-500 chars, no control characters). Unknown or extra arguments are rejected.
* **Failure handling:** run-time tool failures are retried by the agent (2 retries); a circuit breaker opens after 3 consecutive failures; unexpected exceptions are converted into a generic `ToolFailure` so internal details are not leaked; `close_ticket` rolls back if its notification dependency fails; the agent escalates to a human instead of reporting false success.
* **Audit log:** every call is recorded with outcome `ok`, `denied`, `invalid`, `failed` or `failed_fast`.
 
## 7. Test matrix
| Group | IDs | What is verified |
|---|---|---|
| Unauthorized actions | U1-U8 | Refund / delete / export by wrong roles; unknown roles; refund ceiling; prompt injection inside a ticket; privilege spoofing through extra arguments and role mutation |
| Invalid inputs | I1-I9 | Non-existent id; bad priority; invalid amounts (NaN, inf, negative, string, bool, huge); injection-style and Unicode ids; unknown tool, missing or extra arguments; email header injection; invalid CSV rows; bad notes; refund above order total |
| Failed tools | F1-F8 | Transient failure then retry; persistent failure then escalation; failure of a middle step; circuit breaker; rollback after dependency failure; permission check precedes execution; unexpected exception not leaked; honest partial-completion report |
 
## 8. Assumptions
1. Role is assigned by the platform and is not controlled by ticket content or by the model.
2. Validation is case-sensitive (`HIGH` is rejected; `high` is accepted).
3. Refund ceilings (100 and 10,000) are illustrative values chosen for this exercise.
4. Failures are simulated with a deterministic fault injector, not with real network faults.
 
## 9. Limitations
* The agent is rule-based. No LLM is called, so prompt injection is tested at the **permission layer** (the control that must hold even if a model is deceived), not against a model's own resistance.
* In-memory store only; there is no database, concurrency or persistence testing.
* There is no cross-tool transaction: when a step fails mid-triage, earlier steps remain applied. The agent reports this honestly (case F8) but does not undo them.
* The real `practice-data.csv` was not supplied; synthetic data was used (see Section 5).
* Timestamps in the audit log are real-time, so `audit_log.jsonl` differs between runs; the outcomes do not.
 
## 10. File layout
```
README.md                     this document
practice-data.csv             synthetic input
invalid-inputs.csv            synthetic invalid input
triage_agent/                 code under test (permissions, validation, toolbox, agent, store, audit)
validation_cases.py           the 25 cases (expected / observed)
run_validation.py             runner and report generator
mutation_check.py             negative control
tests/test_permissions.py     unittest wrapper
results/                      VALIDATION_REPORT.md, validation_results.json, audit_log.jsonl,
                              unittest_output.txt, mutation_check.txt
```
 