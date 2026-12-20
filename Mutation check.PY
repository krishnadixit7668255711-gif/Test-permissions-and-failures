"""Negative control: deliberately BREAK the permission layer and confirm the suite notices.
A test suite that still passes against a broken system proves nothing."""
import triage_agent.toolbox as tbx
from validation_cases import CASES, make_env

tbx.authorize_tool = lambda role, tool: None            # sabotage: allow everything
tbx.authorize_args = lambda role, tool, args: None      # sabotage: no refund ceiling

failed = []
for c in CASES:
    try:
        ok = c.run(make_env(c.faults))[0]
    except Exception:
        ok = False
    if not ok:
        failed.append(c.id)
print("Permission layer sabotaged (authorize_* = no-op).")
print(f"Cases that now FAIL (i.e. detect the defect): {failed}")
expected = {"U1", "U2", "U3", "U4", "U5", "U6", "U7", "F6"}
print("All permission-related cases detected the sabotage:", expected <= set(failed))
