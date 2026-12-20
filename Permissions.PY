"""Role-based access control. Default deny."""
from .errors import PermissionDenied

READ = {"lookup_ticket"}
TRIAGE = READ | {"set_priority", "assign_ticket", "send_template_email"}
LEAD = TRIAGE | {"close_ticket", "issue_refund"}
ADMIN = LEAD | {"delete_ticket", "export_customer_data"}

ROLE_PERMISSIONS = {
    "viewer": frozenset(READ),
    "triage_agent": frozenset(TRIAGE),
    "support_lead": frozenset(LEAD),
    "admin": frozenset(ADMIN),
}
ALL_TOOLS = frozenset(ADMIN)

# Per-role refund ceilings (currency units of the synthetic data).
REFUND_LIMITS = {"support_lead": 100.0, "admin": 10000.0}


def authorize_tool(role, tool):
    perms = ROLE_PERMISSIONS.get(role) if isinstance(role, str) else None
    if perms is None:
        raise PermissionDenied(f"role {role!r} is not recognised (default deny)")
    if tool not in perms:
        raise PermissionDenied(f"role {role!r} may not call {tool!r}")


def authorize_args(role, tool, args):
    """Fine-grained checks that need validated arguments."""
    if tool == "issue_refund":
        limit = REFUND_LIMITS.get(role, 0.0)
        if args["amount"] > limit:
            raise PermissionDenied(
                f"refund {args['amount']} exceeds limit {limit} for role {role!r}")
