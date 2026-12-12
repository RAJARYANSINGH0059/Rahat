"""Lender-owned relief policy + human approval queue.

Legal frame (RBI NBFC Resolution of Stressed Assets Amendment Directions 2026, Chapter VI-A,
effective 1 Jul 2026, as read from public summaries - verify against the RBI text before use):
  * calamity must be DECLARED by Central/State Government;
  * eligible accounts: 'Standard' and not in default > 30 days at the calamity date;
  * resolution invoked within 45 days and implemented within 135 days of declaration;
  * lender may act suo motu on the committee's recommendation; borrower may opt out.
Para 105A: NBFC may, at its discretion, waive/reduce FEES for up to one year in calamity areas.
Rahat never declares a calamity and never moves money without a named human approver.
"""
from dataclasses import dataclass, field
from datetime import date, timedelta

ELIGIBLE_MAX_DPD = 30
INVOKE_WINDOW_DAYS = 45
IMPLEMENT_WINDOW_DAYS = 135


@dataclass
class LenderPolicy:
    name: str = "Demo Lender (configurable)"
    pause_contact_early_warning: bool = True       # allowed before any declaration
    fee_waiver_early_warning: bool = True          # voluntary, fee-only (para 105A style)
    restructure_requires_declaration: bool = True  # Chapter VI-A path
    max_fee_waiver_months: int = 12
    approver_roles: tuple = ("credit_manager", "collections_head")


@dataclass
class Borrower:
    merchant_id: str
    cluster: str
    days_past_due: int
    asset_class: str = "Standard"
    outstanding: float = 0.0
    language: str = "hi"


@dataclass
class Action:
    merchant_id: str
    kind: str
    money_move: bool
    reason: str
    status: str = "pending_approval"
    approver: str = ""
    audit: list = field(default_factory=list)


def eligible(b: Borrower, calamity_date_dpd=None) -> bool:
    dpd = b.days_past_due if calamity_date_dpd is None else calamity_date_dpd
    return b.asset_class == "Standard" and dpd <= ELIGIBLE_MAX_DPD


def windows(declaration: date):
    return dict(invoke_by=declaration + timedelta(days=INVOKE_WINDOW_DAYS),
                implement_by=declaration + timedelta(days=IMPLEMENT_WINDOW_DAYS))


def plan(borrowers, policy: LenderPolicy, declared: bool):
    """Return proposed actions for borrowers in a flagged cluster."""
    out = []
    for b in borrowers:
        if not eligible(b):
            out.append(Action(b.merchant_id, "none", False,
                              f"Not eligible: {b.asset_class}, {b.days_past_due} DPD (>{ELIGIBLE_MAX_DPD})", status="skipped"))
            continue
        if policy.pause_contact_early_warning or declared:
            out.append(Action(b.merchant_id, "pause_collection_contact", False,
                              "Shock detected in cluster; protect merchant from recovery calls"))
        if declared and policy.restructure_requires_declaration:
            out.append(Action(b.merchant_id, "restructure_offer", True,
                              "Government declaration + committee relief: Chapter VI-A path"))
        elif policy.fee_waiver_early_warning:
            out.append(Action(b.merchant_id, "fee_waiver_offer", True,
                              "Voluntary fee-only relief (no declaration yet)"))
        out.append(Action(b.merchant_id, "soundbox_message", False, "Notify merchant in own language"))
    return out


def approve(action: Action, approver: str, policy: LenderPolicy, when="now"):
    """Money moves need a named approver in an allowed role. Raises otherwise."""
    if action.status == "skipped":
        raise ValueError("cannot approve a skipped action")
    if action.money_move:
        role = approver.split(":")[0]
        if role not in policy.approver_roles:
            raise PermissionError(f"role '{role}' may not approve money moves")
    action.status, action.approver = "approved", approver
    action.audit.append((when, approver, "approved"))
    return action


def release(action: Action):
    if action.money_move and action.status != "approved":
        raise PermissionError("money move released without approval")
    action.status = "executed" if action.status != "skipped" else action.status
    return action


def plan_recovery(borrowers, policy: LenderPolicy):
    """Recover stage: once payments have recovered, propose restarting small credit for ELIGIBLE borrowers.
    Always a money move -> pending human approval."""
    return [Action(b.merchant_id, "restart_microcredit_offer", True,
                   "Payments recovered toward baseline; offer small restart credit (voluntary)")
            for b in borrowers if eligible(b)]
