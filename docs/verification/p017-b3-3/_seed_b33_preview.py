"""Seed synthetic preview data for P017-B3.3 browser verification."""

from __future__ import annotations

import os
import sys
import uuid
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[3]
VER = Path(__file__).resolve().parent

os.chdir(ROOT)
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(VER))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "preview_settings")

import django

django.setup()

from django.core.management import call_command
from django.db import connections
from django.utils import timezone

from apps.accounts.models import User
from apps.admissions.tests.test_admission_management import make_batch_for_course
from apps.enquiries.tests.factories import make_course
from apps.finance.fee_followup_interactions import (
    get_current_payment_promise,
    latest_interaction_id,
    record_fee_followup_interaction,
    record_interaction_correction,
)
from apps.finance.fee_followups import (
    create_fee_followup,
    latest_assignment_history_id,
    latest_change_event_id,
)
from apps.finance.services import record_payment, reverse_payment
from apps.finance.tests.test_payment_core import make_admission
from common.choices import (
    FeeFollowUpContactMethod,
    FeeFollowUpInteractionOutcome,
    FeeFollowUpPriority,
    PaymentMode,
)

PREVIEW_PASSWORD = "B33Preview!"
TODAY = date.today()


def _frontiers(fu):
    current = get_current_payment_promise(fu)
    return dict(
        expected_assignment_history_id=latest_assignment_history_id(fu),
        expected_change_event_id=latest_change_event_id(fu),
        expected_latest_interaction_id=latest_interaction_id(fu),
        expected_current_promise_id=current.pk if current else None,
    )


def _ix(fu, actor, **kwargs):
    data = dict(
        follow_up=fu,
        actor=actor,
        contact_method=FeeFollowUpContactMethod.PHONE,
        outcome=FeeFollowUpInteractionOutcome.CONTACTED,
        remarks="Synthetic preview interaction.",
        next_follow_up_date=TODAY + timedelta(days=2),
        business_date=TODAY,
        idempotency_key=uuid.uuid4().hex,
        **_frontiers(fu),
    )
    data.update(kwargs)
    return record_fee_followup_interaction(**data)


def _promise(fu, actor, *, amount, promised_date, replace=False, remarks=None):
    next_date = max(promised_date + timedelta(days=1), TODAY + timedelta(days=1))
    return _ix(
        fu,
        actor,
        contact_method=FeeFollowUpContactMethod.WHATSAPP,
        outcome=FeeFollowUpInteractionOutcome.PROMISED_TO_PAY,
        remarks=remarks or "Synthetic promise for browser preview.",
        next_follow_up_date=next_date,
        past_next_date_reason="",
        promised_payment_date=promised_date,
        promised_payment_amount=Decimal(amount),
        past_promised_date_reason=(
            "Preview past promise date for missed display."
            if promised_date < TODAY
            else ""
        ),
        replace_current_promise=replace,
    )


def main() -> dict:
    db_path = Path(connections["default"].settings_dict["NAME"])
    if db_path.exists():
        connections.close_all()
        db_path.unlink()
    call_command("migrate", verbosity=0, interactive=False)

    course = make_course(name="B33 Preview Course", course_code="B3")
    mgr = User.objects.create_user(
        username="b33_mgr", password=PREVIEW_PASSWORD, role=User.Role.MANAGER
    )
    counsellor = User.objects.create_user(
        username="b33_cou", password=PREVIEW_PASSWORD, role=User.Role.COUNSELLOR
    )
    director = User.objects.create_user(
        username="b33_dir", password=PREVIEW_PASSWORD, role=User.Role.DIRECTOR
    )
    admin = User.objects.create_user(
        username="b33_admin", password=PREVIEW_PASSWORD, role=User.Role.ADMIN
    )
    make_batch_for_course(course, user=mgr, mobile="9000900599")

    def _adm(name, mobile, agreed="15000.00", paid="5000.00"):
        adm = make_admission(
            course=course,
            agreed_fee=agreed,
            user=mgr,
            student_name=name,
            mobile=mobile,
        )
        if Decimal(paid) > 0:
            record_payment(
                admission=adm,
                amount=Decimal(paid),
                mode=PaymentMode.CASH,
                user=admin,
                idempotency_key=f"b33-seed-{mobile}",
            )
        return adm

    # Ordinary interaction history detail
    adm_hist = _adm("B33 History Student", "9876630101")
    fu_hist = create_fee_followup(
        admission=adm_hist,
        actor=mgr,
        assigned_to=counsellor,
        priority=FeeFollowUpPriority.MEDIUM,
        next_follow_up_date=TODAY + timedelta(days=3),
        business_date=TODAY,
    )
    ix1 = _ix(fu_hist, counsellor, remarks="First contact — fees explained.")
    _ix(
        fu_hist,
        counsellor,
        outcome=FeeFollowUpInteractionOutcome.NOT_REACHABLE,
        remarks="Second attempt — not reachable.",
        contact_method=FeeFollowUpContactMethod.PHONE,
    )
    record_interaction_correction(
        interaction=ix1,
        actor=counsellor,
        correction_reason="Clarify first remarks for preview.",
        corrected_remarks="First contact — fees explained (corrected).",
        expected_latest_interaction_id=latest_interaction_id(fu_hist),
    )

    # Forms targets (no current promise)
    adm_form = _adm("B33 Form Student", "9876630102")
    fu_form = create_fee_followup(
        admission=adm_form,
        actor=mgr,
        assigned_to=counsellor,
        priority=FeeFollowUpPriority.HIGH,
        next_follow_up_date=TODAY + timedelta(days=1),
        business_date=TODAY,
    )

    # Partial fulfillment
    adm_partial = _adm("B33 Partial Student", "9876630103")
    fu_partial = create_fee_followup(
        admission=adm_partial,
        actor=mgr,
        assigned_to=counsellor,
        priority=FeeFollowUpPriority.MEDIUM,
        next_follow_up_date=TODAY + timedelta(days=5),
        business_date=TODAY,
    )
    _promise(fu_partial, counsellor, amount="5000.00", promised_date=TODAY + timedelta(days=5))
    record_payment(
        admission=adm_partial,
        amount=Decimal("2000.00"),
        mode=PaymentMode.CASH,
        user=admin,
        idempotency_key=uuid.uuid4().hex,
        payment_date=TODAY,
    )

    # Missed
    adm_missed = _adm("B33 Missed Student", "9876630104")
    fu_missed = create_fee_followup(
        admission=adm_missed,
        actor=mgr,
        assigned_to=counsellor,
        priority=FeeFollowUpPriority.HIGH,
        next_follow_up_date=TODAY,
        business_date=TODAY,
    )
    _promise(
        fu_missed,
        counsellor,
        amount="3000.00",
        promised_date=TODAY - timedelta(days=2),
        remarks="Past promise for missed preview.",
    )

    # Fulfilled on time
    adm_ontime = _adm("B33 OnTime Student", "9876630105")
    fu_ontime = create_fee_followup(
        admission=adm_ontime,
        actor=mgr,
        assigned_to=counsellor,
        priority=FeeFollowUpPriority.MEDIUM,
        next_follow_up_date=TODAY + timedelta(days=2),
        business_date=TODAY,
    )
    _promise(fu_ontime, counsellor, amount="4000.00", promised_date=TODAY)
    record_payment(
        admission=adm_ontime,
        amount=Decimal("4000.00"),
        mode=PaymentMode.CASH,
        user=admin,
        idempotency_key=uuid.uuid4().hex,
        payment_date=TODAY,
    )

    # Fulfilled late (mock payment business date after promise)
    adm_late = _adm("B33 Late Student", "9876630106")
    fu_late = create_fee_followup(
        admission=adm_late,
        actor=mgr,
        assigned_to=counsellor,
        priority=FeeFollowUpPriority.LOW,
        next_follow_up_date=TODAY + timedelta(days=2),
        business_date=TODAY,
    )
    _promise(
        fu_late,
        counsellor,
        amount="2500.00",
        promised_date=TODAY - timedelta(days=3),
        remarks="Promise used for late fulfillment preview.",
    )
    p_late = record_payment(
        admission=adm_late,
        amount=Decimal("2500.00"),
        mode=PaymentMode.CASH,
        user=admin,
        idempotency_key=uuid.uuid4().hex,
        payment_date=TODAY,
    )
    # Force classification by patching at display time is unnecessary if promised date is past
    # and payment fulfills — status should be Fulfilled Late.
    _ = p_late

    # Replacement + history (current promise after replace)
    adm_repl = _adm("B33 Replace Student", "9876630107")
    fu_repl = create_fee_followup(
        admission=adm_repl,
        actor=mgr,
        assigned_to=counsellor,
        priority=FeeFollowUpPriority.MEDIUM,
        next_follow_up_date=TODAY + timedelta(days=4),
        business_date=TODAY,
    )
    _promise(fu_repl, counsellor, amount="5000.00", promised_date=TODAY + timedelta(days=3))
    _promise(
        fu_repl,
        counsellor,
        amount="4000.00",
        promised_date=TODAY + timedelta(days=6),
        replace=True,
        remarks="Replacement promise for preview.",
    )

    # Cancel target (has current promise)
    adm_cancel = _adm("B33 Cancel Student", "9876630108")
    fu_cancel = create_fee_followup(
        admission=adm_cancel,
        actor=mgr,
        assigned_to=counsellor,
        priority=FeeFollowUpPriority.MEDIUM,
        next_follow_up_date=TODAY + timedelta(days=2),
        business_date=TODAY,
    )
    _promise(fu_cancel, counsellor, amount="3500.00", promised_date=TODAY + timedelta(days=4))

    from apps.finance.models import FeeFollowUpInteraction as InteractionModel

    correction_ix = InteractionModel.objects.filter(follow_up=fu_hist).order_by("id").first()

    return {
        "database": str(db_path),
        "users": {
            "counsellor": counsellor.username,
            "manager": mgr.username,
            "director": director.username,
        },
        "follow_ups": {
            "history": fu_hist.pk,
            "form": fu_form.pk,
            "partial": fu_partial.pk,
            "missed": fu_missed.pk,
            "ontime": fu_ontime.pk,
            "late": fu_late.pk,
            "replace": fu_repl.pk,
            "cancel": fu_cancel.pk,
        },
        "correction_interaction_id": correction_ix.pk if correction_ix else None,
        "neon_or_production": False,
    }


if __name__ == "__main__":
    print(main())
