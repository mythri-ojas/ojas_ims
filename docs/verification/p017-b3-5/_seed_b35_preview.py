"""Seed synthetic preview data for P017-B3.5 Fee Dues workspace browser verification."""

from __future__ import annotations

import os
import sys
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
VER = Path(__file__).resolve().parent

os.chdir(ROOT)
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(VER))
os.environ["DJANGO_SETTINGS_MODULE"] = "preview_settings"

import django

django.setup()

from django.core.management import call_command
from django.db import connections

from apps.accounts.models import User
from apps.admissions.tests.test_admission_management import make_batch_for_course
from apps.enquiries.tests.factories import make_course
from apps.finance.fee_followup_interactions import record_fee_followup_interaction
from apps.finance.fee_followup_lifecycle import (
    approve_fee_followup_closure,
    request_fee_followup_closure,
    resolve_reopened_outstanding_review_without_followup,
)
from apps.finance.fee_followups import create_fee_followup
from apps.finance.models import FeeFollowUpReopenReview
from apps.finance.services import record_payment, reverse_payment
from apps.finance.tests.test_payment_core import make_admission
from common.choices import (
    FeeFollowUpContactMethod,
    FeeFollowUpInteractionOutcome,
    FeeFollowUpPriority,
    FeeFollowUpReopenReviewStatus,
    FeeFollowUpStatus,
    PaymentMode,
)

PREVIEW_PASSWORD = "B35Preview!"
TODAY = date.today()


def main() -> dict:
    db_path = Path(connections["default"].settings_dict["NAME"])
    if db_path.exists():
        connections.close_all()
        db_path.unlink()
    call_command("migrate", verbosity=0, interactive=False)

    course = make_course(name="B35 Preview Course", course_code="B5")
    manager = User.objects.create_user(
        username="b35_mgr", password=PREVIEW_PASSWORD, role=User.Role.MANAGER
    )
    counsellor = User.objects.create_user(
        username="b35_cou", password=PREVIEW_PASSWORD, role=User.Role.COUNSELLOR
    )
    director = User.objects.create_user(
        username="b35_dir", password=PREVIEW_PASSWORD, role=User.Role.DIRECTOR
    )
    admin = User.objects.create_user(
        username="b35_admin", password=PREVIEW_PASSWORD, role=User.Role.ADMIN
    )
    make_batch_for_course(course, user=manager, mobile="9000900799")

    def _adm(name, mobile, agreed="15000.00"):
        return make_admission(
            course=course,
            agreed_fee=agreed,
            user=manager,
            student_name=name,
            mobile=mobile,
        )

    def _pay(adm, amount, key):
        return record_payment(
            admission=adm,
            amount=amount,
            mode=PaymentMode.CASH,
            user=admin,
            idempotency_key=key,
            external_reference="",
        )

    def _fu(adm, *, next_date, assignee=counsellor, priority=FeeFollowUpPriority.MEDIUM):
        kwargs = {
            "admission": adm,
            "actor": manager,
            "assigned_to": assignee,
            "priority": priority,
            "next_follow_up_date": next_date,
        }
        if next_date < TODAY:
            kwargs["past_date_reason"] = "B35 preview overdue seed"
        return create_fee_followup(**kwargs)

    # Outstanding / installments population
    outstanding = _adm("Outstanding Student", "9876508001")
    _pay(outstanding, "3000.00", "b35-out-1")

    # Follow-up classifications
    overdue_adm = _adm("Overdue Followup", "9876508002")
    overdue_fu = _fu(overdue_adm, next_date=TODAY - timedelta(days=2), priority=FeeFollowUpPriority.HIGH)

    due_adm = _adm("Due Today Followup", "9876508003")
    due_fu = _fu(due_adm, next_date=TODAY)

    upcoming_adm = _adm("Upcoming Followup", "9876508004")
    upcoming_fu = _fu(upcoming_adm, next_date=TODAY + timedelta(days=4))

    missed_adm = _adm("Missed Promise Student", "9876508005")
    missed_fu = _fu(missed_adm, next_date=TODAY + timedelta(days=1))
    record_fee_followup_interaction(
        follow_up=missed_fu,
        actor=counsellor,
        contact_method=FeeFollowUpContactMethod.PHONE,
        outcome=FeeFollowUpInteractionOutcome.PROMISED_TO_PAY,
        remarks="Missed promise preview",
        next_follow_up_date=TODAY + timedelta(days=2),
        promised_payment_date=TODAY - timedelta(days=1),
        past_promised_date_reason="Backdated for missed preview",
        promised_payment_amount=Decimal("1000.00"),
    )

    # Pending closure request
    pending_adm = _adm("Pending Closure Student", "9876508006")
    pending_fu = _fu(pending_adm, next_date=TODAY + timedelta(days=1))
    request_fee_followup_closure(
        follow_up=pending_fu,
        actor=counsellor,
        reason="Student requested temporary pause for preview",
    )

    # Closed follow-up
    closed_adm = _adm("Closed Followup Student", "9876508007")
    closed_fu = _fu(closed_adm, next_date=TODAY)
    closed_req = request_fee_followup_closure(
        follow_up=closed_fu,
        actor=counsellor,
        reason="Manual close for closed filter preview",
    )
    closed_fu = approve_fee_followup_closure(
        closure_request=closed_req, actor=manager
    )

    # Historical approved/rejected/withdrawn via separate admissions
    hist_adm = _adm("Historical Closure Student", "9876508008")
    hist_fu = _fu(hist_adm, next_date=TODAY + timedelta(days=1))
    hist_req = request_fee_followup_closure(
        follow_up=hist_fu,
        actor=counsellor,
        reason="Will withdraw for historical filter",
    )
    from apps.finance.fee_followup_lifecycle import withdraw_fee_followup_closure_request

    withdraw_fee_followup_closure_request(
        closure_request=hist_req,
        actor=counsellor,
        withdrawal_reason="Withdrawn for historical status filter preview",
    )

    # Reopened review pending + resolved
    reopen_adm = _adm("Reopen Review Student", "9876508009", agreed="10000.00")
    reopen_fu = _fu(reopen_adm, next_date=TODAY)
    settle_pay = _pay(reopen_adm, "10000.00", "b35-reopen-settle")
    reopen_fu.refresh_from_db()
    assert reopen_fu.status == FeeFollowUpStatus.CLOSED
    reverse_payment(
        payment=settle_pay,
        user=director,
        reason="B35 reopen preview reversal",
    )
    pending_review = (
        FeeFollowUpReopenReview.objects.filter(
            admission=reopen_adm, status=FeeFollowUpReopenReviewStatus.PENDING
        )
        .order_by("-id")
        .first()
    )

    resolved_adm = _adm("Resolved Review Student", "9876508010", agreed="8000.00")
    resolved_fu = _fu(resolved_adm, next_date=TODAY)
    resolved_pay = _pay(resolved_adm, "8000.00", "b35-resolved-settle")
    resolved_fu.refresh_from_db()
    reverse_payment(
        payment=resolved_pay,
        user=director,
        reason="B35 resolved review preview reversal",
    )
    resolved_review = (
        FeeFollowUpReopenReview.objects.filter(
            admission=resolved_adm, status=FeeFollowUpReopenReviewStatus.PENDING
        )
        .order_by("-id")
        .first()
    )
    resolve_reopened_outstanding_review_without_followup(
        review=resolved_review,
        actor=manager,
        resolution_reason="Resolved without follow-up for preview history",
    )

    return {
        "users": {
            "admin": admin.username,
            "manager": manager.username,
            "counsellor": counsellor.username,
            "director": director.username,
        },
        "follow_ups": {
            "overdue": overdue_fu.pk,
            "due_today": due_fu.pk,
            "upcoming": upcoming_fu.pk,
            "missed": missed_fu.pk,
            "pending_closure": pending_fu.pk,
            "closed": closed_fu.pk,
        },
        "reopen_reviews": {
            "pending": pending_review.pk if pending_review else None,
            "resolved": resolved_review.pk if resolved_review else None,
        },
        "password": PREVIEW_PASSWORD,
    }


if __name__ == "__main__":
    import json

    print(json.dumps(main(), indent=2, default=str))
