"""Isolate the ₹4,000 cross-period reversal on its reversal date."""

from __future__ import annotations

import json
import os
import sys
from datetime import date, datetime, time
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
os.chdir(ROOT)
sys.path.insert(0, str(ROOT))
os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings.test"
os.environ["DATABASE_URL"] = "sqlite:///:memory:"

import django

django.setup()

from django.test.runner import DiscoverRunner
from django.test.utils import setup_test_environment
from django.utils import timezone

setup_test_environment()
runner = DiscoverRunner(verbosity=0, interactive=False)
old_config = runner.setup_databases()

from apps.accounts.models import User
from apps.enquiries.tests.factories import make_course, make_user
from apps.finance.models import Payment
from apps.finance.services import record_payment, reverse_payment
from apps.finance.tests.test_payment_core import make_admission
from apps.finance.unified_financial_reporting import PERIOD_CUSTOM, evaluate_metric
from common.choices import PaymentMode, PaymentStatus

M = Decimal
IST = ZoneInfo("Asia/Kolkata")


def D(value) -> str:
    return str(Decimal(value).quantize(Decimal("0.01")))


def main() -> int:
    director = make_user(username="b2a3_dir", role=User.Role.DIRECTOR, is_staff=True)
    manager = make_user(username="b2a3_mgr", role=User.Role.MANAGER, is_staff=True)
    finance = make_user(username="b2a3_fin", role=User.Role.FINANCE, is_staff=True)
    course = make_course(name="B2A Cross Course", course_code="BC")
    adm = make_admission(
        course=course,
        agreed_fee="15000.00",
        user=manager,
        student_name="Cross Period Day",
        mobile="9877005017",
    )
    modes = {}
    for mode, amount, ref, key in (
        (PaymentMode.CASH, "1000.00", "", "day-cash"),
        (PaymentMode.UPI, "2000.00", "UPI-DAY", "day-upi"),
        (PaymentMode.BANK_TRANSFER, "3000.00", "NEFT-DAY", "day-bank"),
        (PaymentMode.CARD, "400.00", "CARD-DAY", "day-card"),
    ):
        record_payment(
            admission=adm,
            amount=M(amount),
            mode=mode,
            user=finance,
            external_reference=ref,
            idempotency_key=key,
        )
        modes[str(mode)] = amount

    xp = record_payment(
        admission=adm,
        amount=M("4000.00"),
        mode=PaymentMode.CASH,
        user=finance,
        idempotency_key="xp-day-4000",
    )
    Payment.objects.filter(pk=xp.pk).update(payment_date=date(2026, 11, 15))
    reverse_payment(payment=xp, user=director, reason="isolated day reverse")
    Payment.objects.filter(pk=xp.pk).update(
        reversed_at=timezone.make_aware(datetime.combine(date(2026, 12, 15), time(12, 0)), IST)
    )
    xp.refresh_from_db()

    nov = dict(preset=PERIOD_CUSTOM, start=date(2026, 11, 1), end=date(2026, 11, 30))
    day = dict(preset=PERIOD_CUSTOM, start=date(2026, 12, 15), end=date(2026, 12, 15))
    dec = dict(preset=PERIOD_CUSTOM, start=date(2026, 12, 1), end=date(2026, 12, 31))

    today = timezone.localdate()
    posted = Payment.objects.filter(payment_date=today, status=PaymentStatus.POSTED)
    by_mode = {}
    for mode, _label in PaymentMode.choices:
        by_mode[str(mode)] = D(sum((p.amount for p in posted if p.mode == mode), Decimal("0.00")))
    cash = M(by_mode.get("CASH", "0.00"))
    online = sum((M(v) for k, v in by_mode.items() if k != "CASH"), Decimal("0.00"))

    result = {
        "event": {
            "amount": D(xp.amount),
            "status": xp.status,
            "payment_date": str(xp.payment_date),
            "reversed_at": timezone.localtime(xp.reversed_at, IST).isoformat(),
        },
        "period_a_november": {
            "gross": D(evaluate_metric(director, "UF-STU-GROSS", **nov).amount),
            "valid": D(evaluate_metric(director, "UF-STU-VALID", **nov).amount),
            "rev": D(evaluate_metric(director, "UF-STU-REV", **nov).amount),
            "net": D(evaluate_metric(director, "UF-STU-NET", **nov).amount),
        },
        "period_b_reversal_day": {
            "gross": D(evaluate_metric(director, "UF-STU-GROSS", **day).amount),
            "valid": D(evaluate_metric(director, "UF-STU-VALID", **day).amount),
            "rev": D(evaluate_metric(director, "UF-STU-REV", **day).amount),
            "net": D(evaluate_metric(director, "UF-STU-NET", **day).amount),
        },
        "period_b_december": {
            "gross": D(evaluate_metric(director, "UF-STU-GROSS", **dec).amount),
            "valid": D(evaluate_metric(director, "UF-STU-VALID", **dec).amount),
            "rev": D(evaluate_metric(director, "UF-STU-REV", **dec).amount),
            "net": D(evaluate_metric(director, "UF-STU-NET", **dec).amount),
        },
        "daily_collections": {
            "payment_date": str(today),
            "posted_by_mode": by_mode,
            "cash": D(cash),
            "online": D(online),
            "posted_total": D(sum((p.amount for p in posted), Decimal("0.00"))),
        },
    }
    expected_day_rev = M("4000.00")
    expected_day_net = M("-4000.00")
    result["variance"] = {
        "period_a_gross": D(M(result["period_a_november"]["gross"]) - M("4000.00")),
        "period_a_valid": D(M(result["period_a_november"]["valid"]) - M("0.00")),
        "period_b_rev": D(M(result["period_b_reversal_day"]["rev"]) - expected_day_rev),
        "period_b_net": D(M(result["period_b_reversal_day"]["net"]) - expected_day_net),
    }
    path = HERE / "b2a-cross-period.json"
    path.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    finally:
        runner.teardown_databases(old_config)
