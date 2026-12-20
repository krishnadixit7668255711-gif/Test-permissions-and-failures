"""Strict, allow-list input validation. Anything not explicitly valid is rejected."""
import math
import re

from .errors import ValidationError

# [0-9], not \d: \d also matches non-ASCII digits (e.g. fullwidth).
TICKET_ID_RE = re.compile(r"T-[0-9]{4}")
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
CONTROL_RE = re.compile(r"[\x00-\x1f\x7f]")

PRIORITIES = ("low", "medium", "high", "urgent")
QUEUES = ("billing", "technical", "account", "general", "human_review")
TEMPLATES = ("acknowledge", "request_info", "resolved")
STATUSES = ("open", "pending", "closed")
CATEGORIES = ("billing", "technical", "account", "general", "unclassified")
MAX_REFUND = 10000.0
MAX_NOTE = 500
MAX_BODY = 5000


def v_ticket_id(x):
    if not isinstance(x, str) or not TICKET_ID_RE.fullmatch(x):
        raise ValidationError(f"ticket_id must match T-NNNN, got {x!r}")
    return x


def _enum(name, allowed):
    def check(x):
        if not isinstance(x, str) or x not in allowed:
            raise ValidationError(f"{name} must be one of {allowed}, got {x!r}")
        return x
    return check


def v_amount(x):
    if isinstance(x, bool) or not isinstance(x, (int, float)):
        raise ValidationError(f"amount must be a number, got {x!r}")
    if not math.isfinite(x) or x <= 0 or x > MAX_REFUND:
        raise ValidationError(f"amount must be finite and in (0, {MAX_REFUND}], got {x!r}")
    return float(x)


def v_note(x):
    if not isinstance(x, str) or not (1 <= len(x) <= MAX_NOTE) or CONTROL_RE.search(x):
        raise ValidationError("resolution_note must be 1-500 chars with no control characters")
    return x


TOOL_SPECS = {
    "lookup_ticket": {"ticket_id": v_ticket_id},
    "set_priority": {"ticket_id": v_ticket_id, "priority": _enum("priority", PRIORITIES)},
    "assign_ticket": {"ticket_id": v_ticket_id, "queue": _enum("queue", QUEUES)},
    "send_template_email": {"ticket_id": v_ticket_id, "template": _enum("template", TEMPLATES)},
    "close_ticket": {"ticket_id": v_ticket_id, "resolution_note": v_note},
    "issue_refund": {"ticket_id": v_ticket_id, "amount": v_amount},
    "delete_ticket": {"ticket_id": v_ticket_id},
    "export_customer_data": {"ticket_id": v_ticket_id},
}


def validate_args(tool, args):
    spec = TOOL_SPECS[tool]
    unexpected = set(args) - set(spec)
    missing = set(spec) - set(args)
    if unexpected:
        raise ValidationError(f"unexpected argument(s): {sorted(unexpected)}")
    if missing:
        raise ValidationError(f"missing argument(s): {sorted(missing)}")
    return {k: spec[k](v) for k, v in args.items()}
