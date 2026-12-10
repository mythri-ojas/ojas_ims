"""Isolated distribution and cross-period reconciliation for P022-B2A."""

from __future__ import annotations

import json
import os
import sys
from datetime import date, datetime, time, timedelta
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
from apps.admissions.models import Admission
from apps.core.dashboard_fee_dues import build_fee_dues_dashboard_context
from apps.enquiries.tests.factories import make_course, make_user
from apps.finance.fee_dues import pending_fee_base_queryset
from apps.finance.fee_installments import (
    aggregate_portfolio_due_summary,
    build_admission_due_breakdown,
    business_today,
)
from apps.finance.fee_schedules import (
    create_draft_fee_schedule,
    execute_schedule_activation_transaction,
)
from apps.finance.models import Payment
from apps.finance.services import net_paid, outstanding_balance, record_payment, reverse_payment
from apps.finance.tests.test_payment_core import make_admission
from apps.finance.unified_financial_reporting import PERIOD_CUSTOM, evaluate_metric
from common.choices import PaymentMode, PaymentStatus

M = Decimal
ZERO = Decimal("0.00")
IST = ZoneInfo("Asia/Kolkata")


def D(value) -> str:
    return str(Decimal(value).quantize(Decimal("0.01")))


def pay(admission, amount, *, key, user):
    return record_payment(
        admission=admission,
        amount=M(amount),
        mode=PaymentMode.CASH,
        user=user,
        idempotency_key=key,
    )


def main() -> int:
    director = make_user(username="b2a2_dir", role=User.Role.DIRECTOR, is_staff=True)
    manager = make_user(username="b2a2_mgr", role=User.Role.MANAGER, is_staff=True)
    finance = make_user(username="b2a2_fin", role=User.Role.FINANCE, is_staff=True)
    counsellor = make_user(username="b2a2_cou", role=User.Role.COUNSELLOR)
    course = make_course(name="B2A Dist Course", course_code="BD")
    course.standard_fee = M("18000.00")
    course.save(update_fields=["standard_fee", "updated_at"])
    today = business_today()
    constructed = []

    def scheduled(name, mobile, outstanding_target, installments, agreed="15000.00"):
        prepaid = M(agreed) - M(outstanding_target)
        adm = make_admission(
            course=course,
            agreed_fee=agreed,
            user=manager,
            student_name=name,
            mobile=mobile,
        )
        if prepaid > ZERO:
            pay(adm, prepaid, key=f"dist-{mobile}", user=finance)
        draft = create_draft_fee_schedule(
            admission=adm,
            user=counsellor,
            installments=installments,
            expected_outstanding=outstanding_balance(adm),
        )
        execute_schedule_activation_transaction(
            schedule=draft, user=director, allow_synthetic_verification=True
        )
        constructed.append(adm)
        return adm

    scheduled(
        "Dist Overdue",
        "9877004012",
        "7000.00",
        [
            {
                "amount": M("7000.00"),
                "due_date": today - timedelta(days=3),
                "past_due_date_reason": "Prior commitment",
            }
        ],
    )
    scheduled(
        "Dist Due Today",
        "9877004013",
        "3000.00",
        [{"amount": M("3000.00"), "due_date": today}],
    )
    scheduled(
        "Dist Upcoming",
        "9877004014",
        "10000.00",
        [{"amount": M("10000.00"), "due_date": today + timedelta(days=10)}],
    )
    uns = make_admission(
        course=course,
        agreed_fee="15000.00",
        user=manager,
        student_name="Dist Unscheduled",
        mobile="9877004015",
    )
    pay(uns, "10000.00", key="dist-uns", user=finance)
    constructed.append(uns)

    rev = make_admission(
        course=course,
        agreed_fee="5000.00",
        user=manager,
        student_name="Dist Review",
        mobile="9877004016",
    )
    pay(rev, "3000.00", key="dist-rev-base", user=finance)
    draft = create_draft_fee_schedule(
        admission=rev,
        user=counsellor,
        installments=[{"amount": M("2000.00"), "due_date": today + timedelta(days=4)}],
        expected_outstanding=M("2000.00"),
    )
    execute_schedule_activation_transaction(
        schedule=draft, user=director, allow_synthetic_verification=True
    )
    settle = pay(rev, "2000.00", key="dist-rev-settle", user=finance)
    reverse_payment(payment=settle, user=director, reason="review outstanding")
    # Settled then reversed returns to pending outstanding.
    constructed.append(rev)

    rows = []
    for adm in constructed:
        adm.refresh_from_db()
        b = build_admission_due_breakdown(adm, business_date=today)
        rows.append(
            {
                "admission": adm.student_name,
                "outstanding": D(outstanding_balance(adm)),
                "overdue": D(b.confirmed_overdue),
                "due_today": D(b.due_today),
                "upcoming": D(b.upcoming_scheduled),
                "unscheduled": D(b.unscheduled_outstanding),
                "review_required": D(b.review_required_outstanding),
                "review_flag": bool(b.review_required),
            }
        )

    summary = aggregate_portfolio_due_summary(constructed, business_date=today)
    category_sum = (
        summary.confirmed_overdue
        + summary.due_today
        + summary.upcoming_scheduled
        + summary.unscheduled_outstanding
        + summary.review_required_outstanding
    )
    outstanding_sum = sum((outstanding_balance(a) for a in constructed), ZERO)

    pending = list(pending_fee_base_queryset())
    dash_summary = aggregate_portfolio_due_summary(pending, business_date=today)
    dash = build_fee_dues_dashboard_context(director)
    cards = {c["key"]: D(c["amount"]) for c in dash.get("fee_dues_financial_cards") or [] if "amount" in c}
    dist = dash.get("fee_dues_distribution") or {}

    xp_adm = make_admission(
        course=course,
        agreed_fee="15000.00",
        user=manager,
        student_name="Cross Period Isolated",
        mobile="9877004017",
    )
    xp = pay(xp_adm, "4000.00", key="xp-4000", user=finance)
    Payment.objects.filter(pk=xp.pk).update(payment_date=date(2026, 11, 15))
    reverse_payment(payment=xp, user=director, reason="isolated cross-period")
    Payment.objects.filter(pk=xp.pk).update(
        reversed_at=timezone.make_aware(datetime.combine(date(2026, 12, 15), time(12, 0)), IST)
    )
    nov = dict(preset=PERIOD_CUSTOM, start=date(2026, 11, 1), end=date(2026, 11, 30))
    dec = dict(preset=PERIOD_CUSTOM, start=date(2026, 12, 1), end=date(2026, 12, 31))
    # Period totals include other November/December student activity in this DB.
    # Event contribution is isolated by subtracting the same metrics after excluding
    # this payment is not available as a filter, so compute event facts and period
    # totals, then recompute period metrics attributable to this payment amount.
    xp.refresh_from_db()

    # Daily collection split for this isolated DB on the local payment date.
    local_today = timezone.localdate()
    mode_posted = {}
    for mode, _label in PaymentMode.choices:
        mode_posted[str(mode)] = D(
            sum(
                (
                    p.amount
                    for p in Payment.objects.filter(
                        payment_date=local_today, mode=mode, status=PaymentStatus.POSTED
                    )
                ),
                ZERO,
            )
        )

    result = {
        "distribution_rows": rows,
        "distribution": {
            "confirmed_overdue": D(summary.confirmed_overdue),
            "due_today": D(summary.due_today),
            "upcoming": D(summary.upcoming_scheduled),
            "unscheduled": D(summary.unscheduled_outstanding),
            "review_required": D(summary.review_required_outstanding),
            "category_sum": D(category_sum),
            "outstanding_sum": D(outstanding_sum),
            "variance": D(category_sum - outstanding_sum),
        },
        "dashboard": {
            "cards": cards,
            "distribution_total": D(dist.get("total", ZERO)) if dist.get("total") is not None else None,
            "distribution_parts_sum": D(dist.get("parts_sum", ZERO))
            if dist.get("parts_sum") is not None
            else None,
            "reconciles": dist.get("reconciles"),
            "review_required_portfolio_amount": D(dist.get("review_required_portfolio_amount", ZERO))
            if dist.get("review_required_portfolio_amount") is not None
            else None,
            "portfolio": {
                "confirmed_overdue": D(dash_summary.confirmed_overdue),
                "due_today": D(dash_summary.due_today),
                "upcoming": D(dash_summary.upcoming_scheduled),
                "unscheduled": D(dash_summary.unscheduled_outstanding),
                "review_required": D(dash_summary.review_required_outstanding),
            },
            "pending_count": len(pending),
        },
        "cross_period": {
            "amount": D(xp.amount),
            "status": xp.status,
            "payment_date": str(xp.payment_date),
            "reversed_at": timezone.localtime(xp.reversed_at, IST).isoformat(),
            "period_a": {
                "gross": D(evaluate_metric(director, "UF-STU-GROSS", **nov).amount),
                "valid": D(evaluate_metric(director, "UF-STU-VALID", **nov).amount),
                "rev": D(evaluate_metric(director, "UF-STU-REV", **nov).amount),
                "net": D(evaluate_metric(director, "UF-STU-NET", **nov).amount),
            },
            "period_b": {
                "gross": D(evaluate_metric(director, "UF-STU-GROSS", **dec).amount),
                "valid": D(evaluate_metric(director, "UF-STU-VALID", **dec).amount),
                "rev": D(evaluate_metric(director, "UF-STU-REV", **dec).amount),
                "net": D(evaluate_metric(director, "UF-STU-NET", **dec).amount),
            },
            "paid_after": D(net_paid(xp_adm)),
            "outstanding_after": D(outstanding_balance(xp_adm)),
        },
        "daily_collections": {
            "payment_date": str(local_today),
            "posted_by_mode": mode_posted,
        },
    }
    # Dashboard card vs portfolio variance
    card_map = {
        "confirmed_overdue": "confirmed_overdue",
        "due_today_fees": "due_today",
        "upcoming_scheduled": "upcoming",
        "unscheduled": "unscheduled",
    }
    variances = {}
    for card_key, port_key in card_map.items():
        if card_key in cards:
            variances[card_key] = D(M(cards[card_key]) - M(result["dashboard"]["portfolio"][port_key]))
    if "total_outstanding" in cards:
        port_total = (
            dash_summary.confirmed_overdue
            + dash_summary.due_today
            + dash_summary.upcoming_scheduled
            + dash_summary.unscheduled_outstanding
            + dash_summary.review_required_outstanding
        )
        variances["total_outstanding_vs_category_sum"] = D(M(cards["total_outstanding"]) - port_total)
    result["dashboard"]["card_variance"] = variances

    path = HERE / "b2a-isolated-recon.json"
    path.write_text(json.dumps(result, indent=2, default=str), encoding="utf-8")
    print(json.dumps(result, indent=2, default=str))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    finally:
        runner.teardown_databases(old_config)
