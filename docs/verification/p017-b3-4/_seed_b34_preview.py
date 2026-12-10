"""Seed synthetic preview data for P017-B3.4 browser verification."""

from __future__ import annotations

import os
import sys
import uuid
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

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

from apps.accounts.models import User
from apps.admissions.tests.test_admission_management import make_batch_for_course
from apps.enquiries.tests.factories import make_course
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
    FeeFollowUpClosureType,
    FeeFollowUpPriority,
    FeeFollowUpReopenReviewStatus,
    FeeFollowUpStatus,
    PaymentMode,
)

PREVIEW_PASSWORD = "B34Preview!"
TODAY = date.today()


def main() -> dict:
    db_path = Path(connections["default"].settings_dict["NAME"])
    if db_path.exists():
        connections.close_all()
        db_path.unlink()
    call_command("migrate", verbosity=0, interactive=False)

    course = make_course(name="B34 Preview Course", course_code="B4")
    mgr_a = User.objects.create_user(
        username="b34_mgr_a", password=PREVIEW_PASSWORD, role=User.Role.MANAGER
    )
    mgr_b = User.objects.create_user(
        username="b34_mgr_b", password=PREVIEW_PASSWORD, role=User.Role.MANAGER
    )
    mgr = mgr_a
    counsellor = User.objects.create_user(
        username="b34_cou", password=PREVIEW_PASSWORD, role=User.Role.COUNSELLOR
    )
    director = User.objects.create_user(
        username="b34_dir", password=PREVIEW_PASSWORD, role=User.Role.DIRECTOR
    )
    admin = User.objects.create_user(
        username="b34_admin", password=PREVIEW_PASSWORD, role=User.Role.ADMIN
    )
    make_batch_for_course(course, user=mgr, mobile="9000900699")

    def _adm(name, mobile, agreed="15000.00", paid="10000.00"):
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
                idempotency_key=f"b34-seed-{mobile}",
            )
        return adm

    def _fu(adm, mobile_suffix: str):
        return create_fee_followup(
            admission=adm,
            actor=mgr,
            assigned_to=counsellor,
            priority=FeeFollowUpPriority.HIGH,
            next_follow_up_date=TODAY + timedelta(days=5),
            business_date=TODAY,
        )

    # 1 — OPEN follow-up detail
    fu_open = _fu(_adm("B34 Open Student", "9876630401"), "0401")

    # 2 — closure request form uses same open follow-up (dedicated alias for runner docs)
    fu_closure_form = fu_open

    # 3–6 — pending closure (detail banner + approve / reject / withdraw forms)
    adm_pending = _adm("B34 Pending Student", "9876630402")
    fu_pending = _fu(adm_pending, "0402")
    request_fee_followup_closure(
        follow_up=fu_pending,
        actor=counsellor,
        reason="Family confirmed offline settlement plan; request closure pending review.",
    )

    # 7 — manually closed
    adm_manual = _adm("B34 Manual Closed", "9876630403")
    fu_manual = _fu(adm_manual, "0403")
    req_manual = request_fee_followup_closure(
        follow_up=fu_manual,
        actor=counsellor,
        reason="Manual closure with positive outstanding noted in preview.",
    )
    approve_fee_followup_closure(
        closure_request=req_manual,
        actor=mgr,
        decision_reason="Approved for browser preview.",
    )
    fu_manual.refresh_from_db()
    assert fu_manual.status == FeeFollowUpStatus.CLOSED
    assert fu_manual.closure_type == FeeFollowUpClosureType.MANUAL_APPROVED

    # 8 — automatically closed via settlement
    adm_auto = _adm("B34 Auto Closed", "9876630404", agreed="15000.00", paid="12000.00")
    fu_auto = _fu(adm_auto, "0404")
    record_payment(
        admission=adm_auto,
        amount=Decimal("3000.00"),
        mode=PaymentMode.CASH,
        user=admin,
        idempotency_key=f"b34-auto-settle-{uuid.uuid4().hex[:8]}",
    )
    fu_auto.refresh_from_db()
    assert fu_auto.status == FeeFollowUpStatus.CLOSED
    assert fu_auto.closure_type == FeeFollowUpClosureType.AUTOMATIC_SETTLEMENT

    # 9 — superseded request history on closed detail
    adm_super = _adm("B34 Superseded Hist", "9876630405", agreed="15000.00", paid="12000.00")
    fu_super = _fu(adm_super, "0405")
    request_fee_followup_closure(
        follow_up=fu_super,
        actor=counsellor,
        reason="Pending closure while collecting final installment (preview).",
    )
    record_payment(
        admission=adm_super,
        amount=Decimal("3000.00"),
        mode=PaymentMode.CASH,
        user=admin,
        idempotency_key=f"b34-super-{uuid.uuid4().hex[:8]}",
    )
    fu_super.refresh_from_db()
    assert fu_super.status == FeeFollowUpStatus.CLOSED

    # 10 — pending reopen review
    adm_reopen = _adm("B34 Reopen Pending", "9876630406")
    fu_reopen_closed = _fu(adm_reopen, "0406")
    record_payment(
        admission=adm_reopen,
        amount=Decimal("5000.00"),
        mode=PaymentMode.CASH,
        user=admin,
        idempotency_key=f"b34-reopen-settle-{uuid.uuid4().hex[:8]}",
    )
    fu_reopen_closed.refresh_from_db()
    payment = adm_reopen.payments.order_by("-id").first()
    reverse_payment(
        payment=payment,
        user=director,
        reason="Synthetic reversal to open reopen review for browser preview.",
    )
    review_pending = FeeFollowUpReopenReview.objects.get(admission=adm_reopen)
    assert review_pending.status == FeeFollowUpReopenReviewStatus.PENDING

    # 11–12 — same resolve URL; existing path needs a second open follow-up on admission
    adm_reopen_existing = _adm("B34 Reopen Existing", "9876630407")
    fu_re_closed = _fu(adm_reopen_existing, "0407")
    record_payment(
        admission=adm_reopen_existing,
        amount=Decimal("5000.00"),
        mode=PaymentMode.CASH,
        user=admin,
        idempotency_key=f"b34-rex-settle-{uuid.uuid4().hex[:8]}",
    )
    fu_re_closed.refresh_from_db()
    pay_re = adm_reopen_existing.payments.order_by("-id").first()
    reverse_payment(
        payment=pay_re,
        user=director,
        reason="Reopen preview with existing open follow-up path.",
    )
    review_existing = FeeFollowUpReopenReview.objects.get(admission=adm_reopen_existing)
    fu_existing_open = _fu(adm_reopen_existing, "0407b")

    # 13 — without path uses pending review on adm_reopen (review_pending)

    # 14 — resolved review history
    adm_resolved = _adm("B34 Reopen Resolved", "9876630408")
    fu_res_closed = _fu(adm_resolved, "0408")
    record_payment(
        admission=adm_resolved,
        amount=Decimal("5000.00"),
        mode=PaymentMode.CASH,
        user=admin,
        idempotency_key=f"b34-res-settle-{uuid.uuid4().hex[:8]}",
    )
    fu_res_closed.refresh_from_db()
    pay_res = adm_resolved.payments.order_by("-id").first()
    reverse_payment(
        payment=pay_res,
        user=director,
        reason="Reopen preview resolved without follow-up.",
    )
    review_resolved = FeeFollowUpReopenReview.objects.get(admission=adm_resolved)
    resolve_reopened_outstanding_review_without_followup(
        review=review_resolved,
        actor=mgr,
        resolution_reason="Management accepts exposure without new task (preview).",
    )
    review_resolved.refresh_from_db()
    assert review_resolved.status == FeeFollowUpReopenReviewStatus.RESOLVED

    # Workflow-only follow-ups (mutated during browser workflows; not used for screenshots)
    fu_wf_request = _fu(_adm("B34 WF Request", "9876630411"), "0411")
    adm_wf_self = _adm("B34 WF Self Approval", "9876630412")
    fu_wf_self = _fu(adm_wf_self, "0412")
    request_fee_followup_closure(
        follow_up=fu_wf_self,
        actor=mgr_b,
        reason="Manager-submitted closure for self-approval guard preview.",
    )
    adm_wf_reject = _adm("B34 WF Reject", "9876630413")
    fu_wf_reject = _fu(adm_wf_reject, "0413")
    request_fee_followup_closure(
        follow_up=fu_wf_reject,
        actor=counsellor,
        reason="Pending request for rejection workflow in browser runner.",
    )
    fu_wf_withdraw = _fu(_adm("B34 WF Withdraw", "9876630414"), "0414")
    fu_wf_approve = _fu(_adm("B34 WF Approve", "9876630415"), "0415")

    adm_wf_reopen = _adm("B34 WF Reopen Resolve", "9876630416")
    fu_wf_re = _fu(adm_wf_reopen, "0416")
    record_payment(
        admission=adm_wf_reopen,
        amount=Decimal("5000.00"),
        mode=PaymentMode.CASH,
        user=admin,
        idempotency_key=f"b34-wf-reopen-{uuid.uuid4().hex[:8]}",
    )
    fu_wf_re.refresh_from_db()
    pay_wf = adm_wf_reopen.payments.order_by("-id").first()
    reverse_payment(
        payment=pay_wf,
        user=director,
        reason="Workflow reopen resolve validation preview.",
    )
    review_wf = FeeFollowUpReopenReview.objects.get(admission=adm_wf_reopen)

    return {
        "database": str(db_path),
        "users": {
            "counsellor": counsellor.username,
            "manager_a": mgr_a.username,
            "manager_b": mgr_b.username,
            "director": director.username,
        },
        "follow_ups": {
            "open": fu_open.pk,
            "closure_form": fu_closure_form.pk,
            "pending": fu_pending.pk,
            "manual_closed": fu_manual.pk,
            "auto_closed": fu_auto.pk,
            "superseded_history": fu_super.pk,
            "existing_open_for_reopen": fu_existing_open.pk,
            "workflow_request": fu_wf_request.pk,
            "workflow_self": fu_wf_self.pk,
            "workflow_reject": fu_wf_reject.pk,
            "workflow_withdraw": fu_wf_withdraw.pk,
            "workflow_approve": fu_wf_approve.pk,
        },
        "reopen_reviews": {
            "pending": review_pending.pk,
            "pending_existing": review_existing.pk,
            "resolved": review_resolved.pk,
            "workflow": review_wf.pk,
        },
        "neon_or_production": False,
    }


if __name__ == "__main__":
    print(main())