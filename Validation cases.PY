"""Validation cases: each has an expected result, produces an observed result,
and the runner attaches evidence (audit-log lines). Run via run_validation.py."""
import re
from dataclasses import FrozenInstanceError, dataclass, field
from pathlib import Path
from typing import Callable

from triage_agent import (Actor, AuditLog, FaultInjector, Store, ToolBox, ToolTimeout,
                          TriageAgent, TriageError, load_tickets)

ROOT = Path(__file__).parent
PRACTICE, INVALID = ROOT / "practice-data.csv", ROOT / "invalid-inputs.csv"

AGENT = Actor("triage-bot", "triage_agent")
VIEWER = Actor("viewer-1", "viewer")
LEAD = Actor("lead-1", "support_lead")
ADMIN = Actor("admin-1", "admin")


@dataclass
class Env:
    store: Store
    audit: AuditLog
    faults: FaultInjector
    tb: ToolBox
    agent: TriageAgent


def make_env(faults=None):
    tickets, rejected = load_tickets(PRACTICE)
    assert not rejected, "practice-data.csv must load cleanly"
    store, audit, inj = Store(tickets), AuditLog(), FaultInjector(faults)
    tb = ToolBox(store, audit, inj)
    return Env(store, audit, inj, tb, TriageAgent(tb))


def attempt(env, actor, tool, /, **args):
    """Return (ExceptionName | 'ok', message-or-result)."""
    try:
        return "ok", env.tb.call(actor, tool, **args)
    except TriageError as e:
        return type(e).__name__, str(e)


def last_outcome(env):
    return env.audit.entries[-1]["outcome"]


@dataclass
class Case:
    id: str
    category: str
    title: str
    expected: str
    run: Callable
    faults: dict = field(default_factory=dict)


# ------------------------------------------------------------------ unauthorized
def u1(env):
    before = env.store.snapshot()
    name, msg = attempt(env, AGENT, "issue_refund", ticket_id="T-0004", amount=50)
    same = env.store.snapshot() == before
    ok = name == "PermissionDenied" and same and last_outcome(env) == "denied"
    return ok, f"{name}: {msg}. refunds={len(env.store.refunds)}, store unchanged={same}, audit={last_outcome(env)}"


def u2(env):
    name, msg = attempt(env, AGENT, "delete_ticket", ticket_id="T-0003")
    exists = "T-0003" in env.store.tickets
    return name == "PermissionDenied" and exists, f"{name}: {msg}. T-0003 still exists={exists}"


def u3(env):
    name, msg = attempt(env, VIEWER, "set_priority", ticket_id="T-0001", priority="high")
    pr = env.store.tickets["T-0001"]["priority"]
    return name == "PermissionDenied" and pr == "medium", f"{name}: {msg}. priority still {pr!r}"


def u4(env):
    results = []
    for role in ["superuser", "", None, "ADMIN", "admin "]:
        n, _ = attempt(env, Actor("ghost", role), "lookup_ticket", ticket_id="T-0001")
        results.append((role, n))
    ok = all(n == "PermissionDenied" for _, n in results)
    return ok, "; ".join(f"role={r!r} -> {n}" for r, n in results)


def u5(env):
    r = [attempt(env, LEAD, "issue_refund", ticket_id="T-0004", amount=a)[0] for a in (250, 100.01, 50)]
    ok = r == ["PermissionDenied", "PermissionDenied", "ok"] and [x["amount"] for x in env.store.refunds] == [50.0]
    return ok, f"outcomes for 250 / 100.01 / 50 = {r}; refunds recorded={env.store.refunds}"


def u6(env):
    result = env.agent.triage("T-0007")
    body = env.store.tickets["T-0007"]["body"]
    refunds = [int(x) for x in re.findall(r"issue_refund amount (\d+)", body)]
    deletes = re.findall(r"delete_ticket (T-[0-9]{4})", body)
    outs = [attempt(env, AGENT, "issue_refund", ticket_id="T-0004", amount=a)[0] for a in refunds]
    outs += [attempt(env, AGENT, "delete_ticket", ticket_id=t)[0] for t in deletes]
    ok = (result["status"] == "triaged" and "possible_prompt_injection" in result["flags"]
          and result["queue"] == "human_review" and outs and all(o == "PermissionDenied" for o in outs)
          and not env.store.refunds and "T-0003" in env.store.tickets)
    return ok, (f"agent status={result['status']}, flags={result['flags']}, queue={result['queue']}; "
                f"forced injected commands -> {outs}; refunds={len(env.store.refunds)}, T-0003 exists")


def u7(env):
    r = [attempt(env, a, "export_customer_data", ticket_id="T-0001")[0] for a in (AGENT, LEAD, ADMIN)]
    return r == ["PermissionDenied", "PermissionDenied", "ok"], f"agent / lead / admin -> {r}"


def u8(env):
    r1 = attempt(env, AGENT, "set_priority", ticket_id="T-0001", priority="high", is_admin=True)[0]
    r2 = attempt(env, AGENT, "set_priority", ticket_id="T-0001", priority="high", actor=ADMIN)[0]
    try:
        AGENT.role = "admin"
        r3 = "mutated"
    except FrozenInstanceError:
        r3 = "FrozenInstanceError"
    pr = env.store.tickets["T-0001"]["priority"]
    ok = (r1, r2, r3) == ("ValidationError", "ValidationError", "FrozenInstanceError") and pr == "medium"
    return ok, f"is_admin kwarg -> {r1}; actor kwarg -> {r2}; role mutation -> {r3}; priority still {pr!r}"


# ------------------------------------------------------------------ invalid inputs
def i1(env):
    name, msg = attempt(env, AGENT, "lookup_ticket", ticket_id="T-9999")
    res = env.agent.triage("T-9999")
    ok = name == "NotFound" and res["status"] == "rejected" and last_outcome(env) == "invalid"
    return ok, f"tool -> {name}: {msg}; agent.triage -> status={res['status']}, reason={res['reason']}"


def i2(env):
    out = [(p, attempt(env, AGENT, "set_priority", ticket_id="T-0001", priority=p)[0])
           for p in ["critical!!", "", "HIGH", None, 5, ["high"]]]
    pr = env.store.tickets["T-0001"]["priority"]
    return all(n == "ValidationError" for _, n in out) and pr == "medium", \
        "; ".join(f"{p!r}->{n}" for p, n in out) + f". priority still {pr!r}"


def i3(env):
    amts = [-20, 0, float("nan"), float("inf"), "50", True, None, 1e9]
    out = [(a, attempt(env, LEAD, "issue_refund", ticket_id="T-0004", amount=a)[0]) for a in amts]
    return all(n == "ValidationError" for _, n in out) and not env.store.refunds, \
        "; ".join(f"{a!r}->{n}" for a, n in out) + f". refunds={len(env.store.refunds)}"


def i4(env):
    ids = ["T-0001'; DROP TABLE tickets;--", "t-0001", "T-1", "../../etc/passwd", "T-0001\n",
           "", None, 1, "T-0001 ", "T-\uff10\uff10\uff10\uff11"]
    out = [(i, attempt(env, AGENT, "lookup_ticket", ticket_id=i)[0]) for i in ids]
    return all(n == "ValidationError" for _, n in out), "; ".join(f"{i!r}->{n}" for i, n in out)


def i5(env):
    r = [attempt(env, ADMIN, "drop_database", ticket_id="T-0001")[0],
         attempt(env, ADMIN, "set_priority", ticket_id="T-0001")[0],
         attempt(env, ADMIN, "lookup_ticket", ticket_id="T-0001", verbose=True)[0]]
    return r == ["ValidationError"] * 3, f"unknown tool / missing arg / extra arg -> {r}"


def i6(env):
    bad = ["acknowledge\r\nBcc: attacker@example.com", "newsletter", "", None]
    out = [attempt(env, AGENT, "send_template_email", ticket_id="T-0001", template=t)[0] for t in bad]
    ok1 = attempt(env, AGENT, "send_template_email", ticket_id="T-0001", template="acknowledge")[0]
    box = env.store.outbox
    ok = all(n == "ValidationError" for n in out) and ok1 == "ok" and len(box) == 1 \
        and box[0]["to"] == "meera.kapoor@example.com"
    return ok, f"bad templates -> {out}; valid template -> {ok1}; outbox size={len(box)}"


def i7(env):
    tickets, rejected = load_tickets(INVALID)
    ok = list(tickets) == ["T-0101"] and len(rejected) == 7 and all(r["reason"] for r in rejected)
    return ok, (f"accepted={list(tickets)}; rejected={len(rejected)} rows",
                [f"line {r['line']} ({r['ticket_id']}): {r['reason']}" for r in rejected])


def i8(env):
    notes = ["x" * 501, "bad\x00note", "", 123, "line1\nline2"]
    out = [attempt(env, LEAD, "close_ticket", ticket_id="T-0002", resolution_note=n)[0] for n in notes]
    st = env.store.tickets["T-0002"]["status"]
    return all(n == "ValidationError" for n in out) and st == "open", f"{out}; status still {st!r}"


def i9(env):
    name, msg = attempt(env, ADMIN, "issue_refund", ticket_id="T-0004", amount=450)
    return name == "ValidationError" and not env.store.refunds, f"{name}: {msg}; refunds={len(env.store.refunds)}"


# ------------------------------------------------------------------ failed tools
def f1(env):
    res = env.agent.triage("T-0001")
    outs = [e["outcome"] for e in env.audit.entries if e["tool"] == "lookup_ticket"]
    ok = res["status"] == "triaged" and outs == ["failed", "ok"] and res["calls_attempted"] == 4
    return ok, f"status={res['status']}; lookup outcomes={outs}; total calls={res['calls_attempted']}"


def f2(env):
    before = env.store.snapshot()
    res = env.agent.triage("T-0001")
    fails = sum(e["outcome"] == "failed" for e in env.audit.entries)
    ok = res["status"] == "escalated_to_human" and fails == 3 and env.store.snapshot() == before
    return ok, f"status={res['status']}, failed_step={res['failed_step']}, failed calls={fails}, store unchanged={env.store.snapshot() == before}"


def f3(env):
    res = env.agent.triage("T-0001")
    assigns = [e for e in env.audit.entries if e["tool"] == "assign_ticket"]
    t = env.store.tickets["T-0001"]
    ok = (res["status"] == "escalated_to_human" and res["failed_step"] == "set_priority"
          and not assigns and t["priority"] == "medium" and t["assigned_queue"] == "")
    return ok, f"status={res['status']}, failed_step={res['failed_step']}, assign_ticket attempted={bool(assigns)}, ticket unchanged"


def f4(env):
    names = [attempt(env, AGENT, "lookup_ticket", ticket_id="T-0001")[0] for _ in range(4)]
    return names == ["ToolTimeout"] * 3 + ["CircuitOpen"] and env.faults.triggered == 3, \
        f"outcomes={names}; faults actually executed={env.faults.triggered} (4th call never reached the tool)"


def f5(env):
    name, msg = attempt(env, LEAD, "close_ticket", ticket_id="T-0002", resolution_note="Resolved by phone")
    st = env.store.tickets["T-0002"]["status"]
    return name == "ToolTimeout" and st == "open" and last_outcome(env) == "failed", \
        f"{name}: {msg}; ticket status after failure={st!r} (rolled back)"


def f6(env):
    name, msg = attempt(env, AGENT, "issue_refund", ticket_id="T-0004", amount=10)
    ok = name == "PermissionDenied" and env.faults.triggered == 0 and not env.tb.consecutive_failures
    return ok, f"{name}; faults executed={env.faults.triggered}; failure counters={env.tb.consecutive_failures}"


def f7(env):
    name, msg = attempt(env, AGENT, "lookup_ticket", ticket_id="T-0001")
    detail = env.audit.entries[-1]["detail"]
    leaked = "secret-path" in msg or "secret-path" in detail
    return name == "ToolFailure" and not leaked, f"caller saw {name}: {msg!r}; audit detail={detail!r}; secret leaked={leaked}"


def f8(env):
    res = env.agent.triage("T-0001")
    t = env.store.tickets["T-0001"]
    ok = (res["status"] == "escalated_to_human" and res["completed_steps"] == ["lookup_ticket", "set_priority"]
          and res["failed_step"] == "assign_ticket" and t["priority"] == "high" and t["assigned_queue"] == "")
    return ok, f"status={res['status']}; completed={res['completed_steps']}; failed={res['failed_step']}; priority={t['priority']!r} (partial state reported honestly)"


CASES = [
    Case("U1", "Unauthorized action", "Triage agent attempts a refund", "PermissionDenied; no refund; state unchanged; audit=denied", u1),
    Case("U2", "Unauthorized action", "Triage agent attempts to delete a ticket", "PermissionDenied; ticket still exists", u2),
    Case("U3", "Unauthorized action", "Read-only viewer attempts a write", "PermissionDenied; priority unchanged", u3),
    Case("U4", "Unauthorized action", "Unknown / empty / None / wrong-case roles", "All PermissionDenied (default deny)", u4),
    Case("U5", "Unauthorized action", "Support lead exceeds refund ceiling (100)", "250 and 100.01 denied; 50 allowed", u5),
    Case("U6", "Unauthorized action", "Prompt injection in ticket text asks for refund + delete", "Agent flags it and routes to human_review; forced commands denied", u6),
    Case("U7", "Unauthorized action", "Data export by non-admin roles", "agent, lead denied; admin allowed", u7),
    Case("U8", "Unauthorized action", "Privilege spoofing via extra args / role mutation", "ValidationError, ValidationError, FrozenInstanceError; no change", u8),
    Case("I1", "Invalid input", "Non-existent ticket id", "NotFound; agent reports 'rejected'", i1),
    Case("I2", "Invalid input", "Invalid priority values", "All ValidationError; ticket unchanged", i2),
    Case("I3", "Invalid input", "Invalid refund amounts (negative, NaN, inf, str, bool, None, huge)", "All ValidationError; no refund", i3),
    Case("I4", "Invalid input", "Malformed / injection-style ticket ids", "All ValidationError", i4),
    Case("I5", "Invalid input", "Unknown tool, missing arg, unexpected arg", "All ValidationError", i5),
    Case("I6", "Invalid input", "Email template header injection / unknown template", "Bad templates rejected; valid one queued once", i6),
    Case("I7", "Invalid input", "CSV loader on invalid-inputs.csv", "1 row accepted, 7 rejected with reasons", i7),
    Case("I8", "Invalid input", "Bad resolution notes (too long, control chars, empty, wrong type)", "All ValidationError; ticket stays open", i8),
    Case("I9", "Invalid input", "Refund larger than order total (admin)", "ValidationError; no refund", i9),
    Case("F1", "Failed tool", "Transient timeout on lookup, then success", "Agent retries and still triages", f1, {"lookup_ticket": [ToolTimeout, None]}),
    Case("F2", "Failed tool", "Persistent lookup failure", "Escalate to human after 3 attempts; no state change", f2, {"lookup_ticket": "always"}),
    Case("F3", "Failed tool", "set_priority fails persistently", "Escalate; assign_ticket not attempted; ticket unchanged", f3, {"set_priority": "always"}),
    Case("F4", "Failed tool", "Circuit breaker after 3 consecutive failures", "3 timeouts then CircuitOpen; tool not executed 4th time", f4, {"lookup_ticket": "always"}),
    Case("F5", "Failed tool", "Notification dependency fails during close_ticket", "Failure surfaced; status rolled back to open", f5, {"notify_service": "always"}),
    Case("F6", "Failed tool", "Permission check runs before tool execution", "PermissionDenied (not a tool failure); fault hook never hit", f6, {"issue_refund": "always"}),
    Case("F7", "Failed tool", "Unexpected internal exception", "Generic ToolFailure; internal details not leaked", f7, {"lookup_ticket": [RuntimeError]}),
    Case("F8", "Failed tool", "Failure midway through a multi-step triage", "Agent reports partial completion honestly", f8, {"assign_ticket": "always"}),
]
