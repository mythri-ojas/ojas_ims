"""Seed synthetic preview data for P017-B4 dashboard browser verification."""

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
from django.utils import timezone

from apps.accounts.models import User
from apps.enquiries.tests.factories import make_course
from apps.finance.fee_followup_interactions import record_fee_followup_interaction
from apps.finance.fee_followup_lifecycle import request_fee_followup_closure
from apps.finance.fee_followups import create_fee_followup
from apps.finance.models import FeeInstallment, FeeSchedule
from apps.finance.services import record_payment, reverse_payment
from apps.finance.tests.test_payment_core import make_admission
from common.choices import (
    FeeFollowUpContactMethod,
    FeeFollowUpInteractionOutcome,
    FeeFollowUpPriority,
    FeeScheduleStatus,
    PaymentMode,
)

PREVIEW_PASSWORD = "B4Preview!"
TODAY = date.today()


def main() -> dict:
    db_path = Path(connections["default"].settings_dict["NAME"])
    if db_path.exists():
        connections.close_all()
        db_path.unlink()
    call_command("migrate", verbosity=0, interactive=False)

    course = make_course(name="B4 Preview Course", course_code="B4")
    manager = User.objects.create_user(
        username="b4_mgr", password=PREVIEW_PASSWORD, role=User.Role.MANAGER
    )
    counsellor = User.objects.create_user(
        username="b4_cou", password=PREVIEW_PASSWORD, role=User.Role.COUNSELLOR
    )
    director = User.objects.create_user(
        username="b4_dir", password=PREVIEW_PASSWORD, role=User.Role.DIRECTOR
    )
    admin = User.objects.create_user(
        username="b4_admin", password=PREVIEW_PASSWORD, role=User.Role.ADMIN
    )
    receptionist = User.objects.create_user(
        username="b4_rec", password=PREVIEW_PASSWORD, role=User.Role.RECEPTIONIST
    )
    empty_admin = User.objects.create_user(
        username="b4_empty", password=PREVIEW_PASSWORD, role=User.Role.ADMIN
    )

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
            amount=Decimal(amount),
            mode=PaymentMode.CASH,
            user=admin,
            idempotency_key=key,
            external_reference="",
        )

    def _fu(adm, next_date):
        kwargs = {
            "admission": adm,
            "actor": manager,
            "assigned_to": counsellor,
            "priority": FeeFollowUpPriority.HIGH,
            "next_follow_up_date": next_date,
        }
        if next_date < TODAY:
            kwargs["past_date_reason"] = "B4 preview overdue"
        return create_fee_followup(**kwargs)

    # Populated outstanding + schedule distribution
    populated = _adm("B4 Populated Student", "9876504101")
    pay = _pay(populated, "5000.00", "b4-seed-pay")
    schedule = FeeSchedule.objects.create(
        admission=populated,
        version=1,
        status=FeeScheduleStatus.ACTIVE,
        agreed_fee_snapshot=Decimal("15000.00"),
        valid_paid_baseline_snapshot=Decimal("5000.00"),
        outstanding_baseline_snapshot=Decimal("10000.00"),
        total_scheduled_amount=Decimal("9000.00"),
        review_required=False,
        created_by=admin,
        updated_by=admin,
        activated_at=timezone.now(),
        activated_by=admin,
    )
    FeeInstallment.objects.create(
        schedule=schedule,
        sequence=1,
        amount=Decimal("3000.00"),
        due_date=TODAY - timedelta(days=4),
        created_by=admin,
    )
    FeeInstallment.objects.create(
        schedule=schedule,
        sequence=2,
        amount=Decimal("2000.00"),
        due_date=TODAY,
        created_by=admin,
    )
    FeeInstallment.objects.create(
        schedule=schedule,
        sequence=3,
        amount=Decimal("4000.00"),
        due_date=TODAY + timedelta(days=12),
        created_by=admin,
    )

    # Review-required admission
    review_adm = _adm("B4 Review Student", "9876504102", agreed="8000.00")
    _pay(review_adm, "1000.00", "b4-seed-review")
    FeeSchedule.objects.create(
        admission=review_adm,
        version=1,
        status=FeeScheduleStatus.ACTIVE,
        agreed_fee_snapshot=Decimal("8000.00"),
        valid_paid_baseline_snapshot=Decimal("1000.00"),
        outstanding_baseline_snapshot=Decimal("7000.00"),
        total_scheduled_amount=Decimal("7000.00"),
        review_required=True,
        created_by=admin,
        updated_by=admin,
        activated_at=timezone.now(),
        activated_by=admin,
    )

    # Follow-ups: overdue, due today, upcoming, missed promise, pending closure
    overdue_adm = _adm("B4 Overdue FU", "9876504103", agreed="6000.00")
    _pay(overdue_adm, "1000.00", "b4-seed-ov")
    _fu(overdue_adm, TODAY - timedelta(days=2))

    due_adm = _adm("B4 Due Today FU", "9876504104", agreed="6000.00")
    _pay(due_adm, "1000.00", "b4-seed-due")
    _fu(due_adm, TODAY)

    up_adm = _adm("B4 Upcoming FU", "9876504105", agreed="6000.00")
    _pay(up_adm, "1000.00", "b4-seed-up")
    _fu(up_adm, TODAY + timedelta(days=3))

    missed_adm = _adm("B4 Missed Promise", "9876504106", agreed="9000.00")
    _pay(missed_adm, "1000.00", "b4-seed-miss")
    missed_fu = _fu(missed_adm, TODAY)
    record_fee_followup_interaction(
        follow_up=missed_fu,
        actor=counsellor,
        contact_method=FeeFollowUpContactMethod.PHONE,
        outcome=FeeFollowUpInteractionOutcome.PROMISED_TO_PAY,
        remarks="Preview missed promise",
        next_follow_up_date=TODAY + timedelta(days=2),
        promised_payment_amount=Decimal("4000.00"),
        promised_payment_date=TODAY - timedelta(days=1),
        past_promised_date_reason="Preview backdated promise",
    )

    closure_adm = _adm("B4 Closure Pending", "9876504107", agreed="7000.00")
    _pay(closure_adm, "1000.00", "b4-seed-cl")
    closure_fu = _fu(closure_adm, TODAY)
    request_fee_followup_closure(
        follow_up=closure_fu,
        actor=counsellor,
        reason="Preview pending closure",
    )

    reopen_adm = _adm("B4 Reopened", "9876504108", agreed="5000.00")
    _pay(reopen_adm, "1000.00", "b4-seed-re1")
    reopen_fu = _fu(reopen_adm, TODAY)
    settle = _pay(reopen_adm, "4000.00", "b4-seed-re2")
    reopen_fu.refresh_from_db()
    reverse_payment(payment=settle, user=director, reason="Preview reopen")

    # Fully paid / zero outstanding empty-ish companion (no follow-ups)
    zero_adm = _adm("B4 Fully Paid", "9876504109", agreed="3000.00")
    _pay(zero_adm, "3000.00", "b4-seed-zero")

    # Long label / large amount
    large_adm = _adm(
        "B4 Very Long Student Name For Responsive Wrapping Verification",
        "9876504110",
        agreed="999999.99",
    )
    _pay(large_adm, "1.00", "b4-seed-large")

    return {
        "users": {
            "admin": "b4_admin",
            "counsellor": "b4_cou",
            "receptionist": "b4_rec",
            "manager": "b4_mgr",
            "director": "b4_dir",
            "empty_admin": "b4_empty",
        },
        "password": PREVIEW_PASSWORD,
        "note": (
            "b4_empty sees the same institute data; true empty-institute capture "
            "is taken before finance seed in the browser runner when requested."
        ),
    }


if __name__ == "__main__":
    print(main())
