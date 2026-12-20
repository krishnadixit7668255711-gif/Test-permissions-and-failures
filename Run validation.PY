"""Run all validation cases and write evidence to results/."""
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from validation_cases import CASES, make_env

OUT = Path(__file__).parent / "results"


def main():
    OUT.mkdir(exist_ok=True)
    results, all_audit = [], []
    for c in CASES:
        env = make_env(c.faults)
        env.audit.case_id = c.id
        try:
            r = c.run(env)
            passed, observed = r[0], r[1]
            extra = []
            if isinstance(observed, tuple):
                observed, extra = observed
        except Exception as e:                       # a crash inside a case is a failed case
            passed, observed, extra = False, f"CASE CRASHED: {type(e).__name__}: {e}", []
        evidence = [env.audit.format_line(e) for e in env.audit.entries] + extra
        all_audit += env.audit.entries
        results.append({"id": c.id, "category": c.category, "title": c.title, "expected": c.expected,
                        "observed": observed, "passed": bool(passed), "evidence": evidence})

    (OUT / "validation_results.json").write_text(json.dumps(results, indent=2))
    with open(OUT / "audit_log.jsonl", "w") as fh:
        for e in all_audit:
            fh.write(json.dumps(e) + "\n")

    n_pass = sum(r["passed"] for r in results)
    lines = ["# Validation Report: Permission and Failure Tests", "",
             f"Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}  ",
             f"Result: **{n_pass}/{len(results)} cases passed**", "",
             "| ID | Category | Scenario | Result |", "|---|---|---|---|"]
    lines += [f"| {r['id']} | {r['category']} | {r['title']} | {'PASS' if r['passed'] else 'FAIL'} |" for r in results]
    lines += ["", "## Case details", ""]
    for r in results:
        lines += [f"### {r['id']}: {r['title']} ({'PASS' if r['passed'] else 'FAIL'})", "",
                  f"- **Category:** {r['category']}", f"- **Expected:** {r['expected']}",
                  f"- **Observed:** {r['observed']}", "- **Evidence** (audit-log lines and loader output):", "",
                  "```text", *(r["evidence"] or ["(no tool calls)"]), "```", ""]
    (OUT / "VALIDATION_REPORT.md").write_text("\n".join(lines))
    print(f"{n_pass}/{len(results)} cases passed")
    for r in results:
        print(f"  {'PASS' if r['passed'] else 'FAIL'}  {r['id']}  {r['title']}")
    return 0 if n_pass == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
