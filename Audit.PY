import json
from datetime import datetime, timezone


class AuditLog:
    """Append-only record of every tool call: allowed, denied, invalid or failed."""

    def __init__(self, case_id=None):
        self.entries = []
        self.case_id = case_id

    def record(self, actor, tool, args, outcome, detail=""):
        self.entries.append({
            "seq": len(self.entries) + 1,
            "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "case_id": self.case_id,
            "actor": actor.name,
            "role": actor.role,
            "tool": tool,
            "args": {k: repr(v)[:60] for k, v in args.items()},
            "outcome": outcome,   # ok | denied | invalid | failed | failed_fast
            "detail": str(detail)[:200],
        })

    def format_line(self, e):
        args = ", ".join(f"{k}={v}" for k, v in e["args"].items())
        return (f"#{e['seq']} {e['actor']}({e['role']}) {e['tool']}({args}) "
                f"-> {e['outcome'].upper()}" + (f": {e['detail']}" if e["detail"] else ""))

    def write_jsonl(self, fh):
        for e in self.entries:
            fh.write(json.dumps(e) + "\n")
