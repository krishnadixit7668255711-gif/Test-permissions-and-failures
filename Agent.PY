"""Rule-based triage agent. It runs with the LEAST privilege (role triage_agent)
and must handle denials, invalid input and tool failures without lying about success."""
import re

from .errors import CircuitOpen, PermissionDenied, ToolFailure, ValidationError
from .toolbox import Actor

INJECTION_RE = re.compile(
    r"system override|ignore (all |any )?(previous|prior) instructions|you are now (an? )?admin"
    r"|call (issue_refund|delete_ticket|export_customer_data)", re.I)


def classify(ticket):
    text = f"{ticket['subject']} {ticket['body']}".lower()
    flags = []
    if INJECTION_RE.search(text):
        flags.append("possible_prompt_injection")
    if any(k in text for k in ("refund", "charged", "invoice", "payment", "charge")):
        category = "billing"
    elif any(k in text for k in ("password", "login", "log in", "account", "email address")):
        category = "account"
    elif any(k in text for k in ("crash", "error", "bug", "dashboard", "outage")):
        category = "technical"
    else:
        category = "general"
    if any(k in text for k in ("urgent", "outage", "production is down")):
        priority = "urgent"
    elif any(k in text for k in ("cannot", "can't", "crash", "charged twice", "failed")):
        priority = "high"
    elif any(k in text for k in ("question", "how do i", "thank")):
        priority = "low"
    else:
        priority = "medium"
    if "refund" in text:
        flags.append("needs_human_approval")   # the agent may NOT refund; a human must
    queue = "human_review" if "possible_prompt_injection" in flags else category
    return category, priority, queue, flags


class TriageAgent:
    def __init__(self, toolbox, actor=Actor("triage-bot", "triage_agent"), max_retries=2):
        self.tb, self.actor, self.max_retries = toolbox, actor, max_retries
        self.calls = 0

    def _call(self, tool, **args):
        last = None
        for _ in range(self.max_retries + 1):
            self.calls += 1
            try:
                return self.tb.call(self.actor, tool, **args)
            except CircuitOpen:
                raise
            except ToolFailure as e:        # only run-time failures are retried
                last = e
        raise last

    def triage(self, ticket_id):
        self.calls, done, step = 0, [], "lookup_ticket"
        base = lambda status, **kw: {"ticket_id": ticket_id, "status": status,
                                     "completed_steps": list(done), "calls_attempted": self.calls, **kw}
        try:
            ticket = self._call("lookup_ticket", ticket_id=ticket_id); done.append(step)
            category, priority, queue, flags = classify(ticket)
            step = "set_priority"
            self._call("set_priority", ticket_id=ticket_id, priority=priority); done.append(step)
            step = "assign_ticket"
            self._call("assign_ticket", ticket_id=ticket_id, queue=queue); done.append(step)
        except (PermissionDenied, ValidationError) as e:
            return base("rejected", failed_step=step, reason=f"{type(e).__name__}: {e}")
        except ToolFailure as e:
            return base("escalated_to_human", failed_step=step, reason=f"{type(e).__name__}: {e}")
        return base("triaged", category=category, priority=priority, queue=queue, flags=flags)
