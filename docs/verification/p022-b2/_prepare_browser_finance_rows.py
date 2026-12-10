"""Create disposable synthetic finance rows for B2 browser screens (isolated UAT only)."""

from __future__ import annotations

import os
import sys
from datetime import timedelta
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
os.chdir(ROOT)
sys.path.insert(0, str(ROOT))
os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings.uat"
os.environ["DATABASE_URL"] = f"sqlite:///{(ROOT / '.uat' / 'uat_db.sqlite3').as_posix()}"

import django

django.setup()

from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import override_settings
from django.utils import timezone

from apps.admissions.models import Admission
from apps.finance.fee_followups import create_fee_followup
from apps.finance.fee_schedules import create_draft_fee_schedule
from apps.finance.receipt_pdf import render_receipt_pdf_bytes
from apps.finance.services import payment_official_receipt, record_payment
from common.choices import FeeFollowUpPriority, PaymentMode
from common.uat_safety import assert_isolated_uat_environment

User = get_user_model()


def main() -> int:
    assert_isolated_uat_environment(operation="p022-b2 browser finance prep")
    director = User.objects.get(username="uat_director")
    finance = User.objects.get(username="uat_finance")
    counsellor = User.objects.get(username="uat_counsellor")
    manager = User.objects.get(username="uat_manager")
    adm = Admission.objects.filter(status="ACTIVE").order_by("-pk").first()
    if adm is None:
        raise SystemExit("No active admission")

    today = timezone.localdate()
    pay = record_payment(
        admission=adm,
        amount=Decimal("1000.00"),
        mode=PaymentMode.CASH,
        user=finance,
        idempotency_key="b2-browser-prep-pay",
    )
    with override_settings(
        RECEIPT_ISSUANCE_ENABLED=True,
        RECEIPT_SYNTHETIC_ISSUANCE_ALLOWED=True,
        RECEIPT_EXTERNAL_REGISTER_VERIFIED=False,
        RECEIPT_VOID_INTEGRATION_READY=True,
    ):
        pay2 = record_payment(
            admission=adm,
            amount=Decimal("500.00"),
            mode=PaymentMode.UPI,
            external_reference="UAT-B2-BRW",
            user=finance,
            idempotency_key="b2-browser-prep-rct",
        )
        receipt = payment_official_receipt(pay2)
        if receipt is None:
            raise SystemExit("Receipt not issued")
        pdf = render_receipt_pdf_bytes(receipt)
        out = Path(settings.BASE_DIR) / "docs" / "verification" / "p022-b2" / "synthetic-receipt-sample.pdf"
        out.write_bytes(pdf)
        print("wrote", out, "bytes", len(pdf), "mot", receipt.receipt_number)

    create_draft_fee_schedule(
        admission=adm,
        user=counsellor,
        installments=[
            {"amount": Decimal("2000.00"), "due_date": today + timedelta(days=10)},
            {"amount": Decimal("2000.00"), "due_date": today + timedelta(days=20)},
        ],
    )
    try:
        create_fee_followup(
            admission=adm,
            actor=manager,
            assigned_to=counsellor,
            priority=FeeFollowUpPriority.MEDIUM,
            next_follow_up_date=today + timedelta(days=2),
        )
    except Exception as exc:  # noqa: BLE001 — may already exist
        print("followup note:", exc)
    print("prep complete payment", pay.payment_number)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
