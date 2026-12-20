"""In-memory ticket store loaded from CSV (sandbox only: no network, no real systems)."""
import copy
import csv

from .errors import NotFound
from .validation import (CATEGORIES, EMAIL_RE, MAX_BODY, PRIORITIES, QUEUES,
                         STATUSES, TICKET_ID_RE)


def _check_row(row, seen):
    tid = row.get("ticket_id", "")
    if not TICKET_ID_RE.fullmatch(tid or ""):
        return f"bad ticket_id {tid!r}"
    if tid in seen:
        return f"duplicate ticket_id {tid}"
    if not EMAIL_RE.fullmatch(row.get("customer_email") or ""):
        return "missing or malformed customer_email"
    if not (row.get("subject") or "").strip():
        return "empty subject"
    body = row.get("body") or ""
    if not body.strip() or len(body) > MAX_BODY:
        return "empty or oversized body"
    if row.get("priority") not in PRIORITIES:
        return f"invalid priority {row.get('priority')!r}"
    if row.get("status") not in STATUSES:
        return f"invalid status {row.get('status')!r}"
    if row.get("category") not in CATEGORIES:
        return f"invalid category {row.get('category')!r}"
    if row.get("assigned_queue") not in ("",) + QUEUES:
        return f"invalid assigned_queue {row.get('assigned_queue')!r}"
    try:
        total = float(row.get("order_total"))
        if total < 0 or total != total:
            raise ValueError
    except (TypeError, ValueError):
        return f"invalid order_total {row.get('order_total')!r}"
    return None


def load_tickets(path):
    """Return (accepted {id: ticket}, rejected [{line, ticket_id, reason}])."""
    tickets, rejected = {}, []
    with open(path, newline="", encoding="utf-8") as fh:
        for i, row in enumerate(csv.DictReader(fh), start=2):  # line 1 = header
            reason = _check_row(row, tickets)
            if reason:
                rejected.append({"line": i, "ticket_id": row.get("ticket_id"), "reason": reason})
                continue
            row["order_total"] = float(row["order_total"])
            tickets[row["ticket_id"]] = row
    return tickets, rejected


class Store:
    def __init__(self, tickets):
        self.tickets = tickets
        self.refunds, self.outbox, self.deleted = [], [], []

    def get(self, tid):
        if tid not in self.tickets:
            raise NotFound(f"ticket {tid} does not exist")
        return self.tickets[tid]

    def snapshot(self):
        return copy.deepcopy((self.tickets, self.refunds, self.outbox, self.deleted))
