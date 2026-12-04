"""Seed synthetic preview data for P017-B3.2 browser verification."""

from __future__ import annotations

import os
import sys
from datetime import date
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
from apps.finance.fee_followups import create_fee_followup
from apps.finance.tests.test_payment_core import make_admission
from apps.finance.services import record_payment
from common.choices import FeeFollowUpPriority, PaymentMode

PREVIEW_PASSWORD = "B32Preview!"


def main() -> dict:
    db_path = Path(connections["default"].settings_dict["NAME"])
    if db_path.exists():
        connections.close_all()
        db_path.unlink()
    call_command("migrate", verbosity=0, interactive=False)

    course = make_course(name="B32 Preview Course", course_code="BP")
    mgr = User.objects.create_user(
        username="b32_mgr", password=PREVIEW_PASSWORD, role=User.Role.MANAGER
    )
    counsellor = User.objects.create_user(
        username="b32_cou", password=PREVIEW_PASSWORD, role=User.Role.COUNSELLOR
    )
    director = User.objects.create_user(
        username="b32_dir", password=PREVIEW_PASSWORD, role=User.Role.DIRECTOR
    )
    finance_user = User.objects.create_user(
        username="b32_fin", password=PREVIEW_PASSWORD, role=User.Role.FINANCE
    )
    admin = User.objects.create_user(
        username="b32_admin", password=PREVIEW_PASSWORD, role=User.Role.ADMIN
    )
    _ = admin
    batch = make_batch_for_course(course, user=mgr, mobile="9000900499")

    adm_create = make_admission(
        course=course,
        agreed_fee="12000.00",
        user=mgr,
        student_name="B32 Create Target",
        mobile="9876620101",
    )
    record_payment(
        admission=adm_create,
        amount=Decimal("2000.00"),
        mode=PaymentMode.CASH,
        user=director,
        idempotency_key="b32-preview-create",
    )

    adm_warn = make_admission(
        course=course,
        agreed_fee="15000.00",
        user=mgr,
        student_name="B32 Inactive Owner",
        mobile="9876620202",
    )
    record_payment(
        admission=adm_warn,
        amount=Decimal("3000.00"),
        mode=PaymentMode.CASH,
        user=director,
        idempotency_key="b32-preview-warn",
    )
    fu = create_fee_followup(
        admission=adm_warn,
        actor=director,
        assigned_to=finance_user,
        priority=FeeFollowUpPriority.HIGH,
        next_follow_up_date=date(2026, 12, 10),
        business_date=date(2026, 12, 4),
    )
    finance_user.is_active = False
    finance_user.save(update_fields=["is_active"])

    payload = {
        "database": str(db_path),
        "users": {
            "counsellor": "b32_cou",
            "manager": "b32_mgr",
            "director": "b32_dir",
        },
        "password": PREVIEW_PASSWORD,
        "admissions": {
            "create_target_pk": adm_create.pk,
            "inactive_owner_pk": adm_warn.pk,
        },
        "follow_up_pk": fu.pk,
        "follow_up_number": fu.follow_up_number,
    }
    print(payload)
    return payload


if __name__ == "__main__":
    main()