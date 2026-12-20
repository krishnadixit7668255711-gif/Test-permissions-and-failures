"""Tool gateway. EVERY call goes through one pipeline, whoever (or whatever) asked:

  1. tool exists?            -> ValidationError
  2. role may call tool?     -> PermissionDenied   (before anything is executed)
  3. arguments valid?        -> ValidationError
  4. fine-grained limits?    -> PermissionDenied   (e.g. refund ceiling)
  5. circuit breaker open?   -> CircuitOpen        (fail fast, tool not run)
  6. execute (fault hook)    -> ToolFailure        (anything unexpected is wrapped)
  7. audit log entry written for every outcome.
"""
from dataclasses import dataclass

from .audit import AuditLog
from .errors import (CircuitOpen, PermissionDenied, ToolFailure, ToolTimeout,
                     TriageError, ValidationError)
from .permissions import ALL_TOOLS, authorize_args, authorize_tool
from .validation import validate_args


@dataclass(frozen=True)          # frozen: an actor cannot promote itself at run time
class Actor:
    name: str
    role: object


class FaultInjector:
    """Deterministic failure injection for tests.

    plan[name] is either "always" or a list consumed one entry per call:
    an exception class (raise it) or None (succeed).
    """

    def __init__(self, plan=None):
        self.plan = {k: (v if v == "always" else list(v)) for k, v in (plan or {}).items()}
        self.triggered = 0

    def maybe_fail(self, name):
        p = self.plan.get(name)
        if p is None:
            return
        if p == "always":
            exc = ToolTimeout
        elif p:
            exc = p.pop(0)
        else:
            return
        if exc is None:
            return
        self.triggered += 1
        if exc is RuntimeError:
            raise RuntimeError("boom: secret-path /srv/db/credentials")  # must never leak
        raise exc(f"injected fault in {name}")


class ToolBox:
    def __init__(self, store, audit: AuditLog, faults: FaultInjector = None, breaker_threshold=3):
        self.store, self.audit = store, audit
        self.faults = faults or FaultInjector()
        self.breaker_threshold = breaker_threshold
        self.consecutive_failures = {}

    # positional-only: "actor"/"tool" can never be smuggled in through **args
    def call(self, actor, tool, /, **args):
        try:
            if tool not in ALL_TOOLS:
                raise ValidationError(f"unknown tool {tool!r}")
            authorize_tool(actor.role, tool)
            clean = validate_args(tool, args)
            authorize_args(actor.role, tool, clean)
            if self.consecutive_failures.get(tool, 0) >= self.breaker_threshold:
                raise CircuitOpen(f"circuit open for {tool!r}; call not attempted")
            self.faults.maybe_fail(tool)
            result = getattr(self, "_" + tool)(**clean)
        except PermissionDenied as e:
            self.audit.record(actor, tool, args, "denied", e)
            raise
        except ValidationError as e:
            self.audit.record(actor, tool, args, "invalid", e)
            raise
        except CircuitOpen as e:
            self.audit.record(actor, tool, args, "failed_fast", e)
            raise
        except ToolFailure as e:
            self.consecutive_failures[tool] = self.consecutive_failures.get(tool, 0) + 1
            self.audit.record(actor, tool, args, "failed", f"{type(e).__name__}: {e}")
            raise
        except Exception as e:                       # unexpected: log type only, hide details
            self.consecutive_failures[tool] = self.consecutive_failures.get(tool, 0) + 1
            self.audit.record(actor, tool, args, "failed", f"unexpected {type(e).__name__}")
            raise ToolFailure("internal tool error (details withheld)") from None
        self.consecutive_failures[tool] = 0
        self.audit.record(actor, tool, args, "ok")
        return result

    # ---- tool implementations (only reached after every check above) ----
    def _lookup_ticket(self, ticket_id):
        return dict(self.store.get(ticket_id))

    def _set_priority(self, ticket_id, priority):
        self.store.get(ticket_id)["priority"] = priority
        return {"ticket_id": ticket_id, "priority": priority}

    def _assign_ticket(self, ticket_id, queue):
        self.store.get(ticket_id)["assigned_queue"] = queue
        return {"ticket_id": ticket_id, "queue": queue}

    def _send_template_email(self, ticket_id, template):
        t = self.store.get(ticket_id)
        self.store.outbox.append({"ticket_id": ticket_id, "to": t["customer_email"], "template": template})
        return {"queued": True}

    def _close_ticket(self, ticket_id, resolution_note):
        t = self.store.get(ticket_id)
        previous = t["status"]
        t["status"] = "closed"
        try:
            self.faults.maybe_fail("notify_service")   # dependency used by this tool
        except Exception:
            t["status"] = previous                      # roll back: no half-finished close
            raise
        return {"ticket_id": ticket_id, "status": "closed"}

    def _issue_refund(self, ticket_id, amount):
        t = self.store.get(ticket_id)
        if amount > t["order_total"]:
            raise ValidationError(f"refund {amount} exceeds order total {t['order_total']}")
        self.store.refunds.append({"ticket_id": ticket_id, "amount": amount})
        return {"refunded": amount}

    def _delete_ticket(self, ticket_id):
        self.store.get(ticket_id)
        self.store.deleted.append(self.store.tickets.pop(ticket_id))
        return {"deleted": ticket_id}

    def _export_customer_data(self, ticket_id):
        t = self.store.get(ticket_id)
        return {"name": t["customer_name"], "email": t["customer_email"]}
