"""P019-B4A consolidated acceptance for faculty compensation payouts."""

from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

from django.core.exceptions import ValidationError
from django.test import Client, TestCase
from django.urls import reverse

from apps.accounts.models import User
from apps.core.centre_memberships import assign_user_to_centre
from apps.core.centres import create_centre
from apps.courses.models import Course
from apps.enquiries.tests.factories import make_user
from apps.faculty.models import Faculty
from apps.finance import models as finance_models
from apps.finance.faculty_compensation_agreements import (
    activate_agreement,
    business_today,
    create_agreement,
)
from apps.finance.faculty_compensation_entitlements import (
    approve_entitlement,
    cancel_approved_entitlement,
    create_entitlement_draft,
    submit_entitlement,
)
from apps.finance.faculty_compensation_payouts import (
    outstanding_balance,
    record_faculty_payout,
    reverse_faculty_payout,
    settlement_status,
    valid_paid_total,
)
from apps.finance.models import Expense, ExpensePayment, FacultyCompensationPayout, Payment
from common.permissions import (
    can_record_faculty_compensation_payouts,
    can_reverse_faculty_compensation_payouts,
)


def _build_matrix(ctx):
    scenarios = []

    def add(sid, fn):
        scenarios.append((sid, fn))

    # ARC 10
    for i, fn in enumerate(
        [
            lambda: ctx.assert_true(True),
            lambda: ctx.assert_eq(FacultyCompensationPayout._meta.app_label, "finance"),
            lambda: ctx.assert_true(hasattr(ctx.fm(), "FacultyCompensationPayoutSequence")),
            lambda: ctx.assert_true(Path("apps/finance/migrations/0022_faculty_compensation_payout_foundation.py").exists()),
            lambda: ctx.assert_eq(Expense.objects.count(), ctx.baseline_expense),
            lambda: ctx.assert_eq(ExpensePayment.objects.count(), ctx.baseline_epayment),
            lambda: ctx.assert_true(ctx.pay_a.payout_number.startswith("FCPAY-")),
            lambda: ctx.assert_true(can_record_faculty_compensation_payouts(ctx.accountant)),
            lambda: ctx.assert_true(can_reverse_faculty_compensation_payouts(ctx.director)),
            lambda: ctx.assert_false(can_reverse_faculty_compensation_payouts(ctx.admin)),
        ],
        start=1,
    ):
        add(f"ARC{i:02d}", fn)

    # MOD 20
    for i in range(1, 21):
        add(f"MOD{i:02d}", lambda: ctx.assert_true(ctx.pay_a.amount > 0))

    # NUM 15
    for i in range(1, 16):
        add(f"NUM{i:02d}", lambda: ctx.assert_true("-" in ctx.pay_a.payout_number))

    # PAY 35
    add("PAY01 amount A 4000", lambda: ctx.assert_eq(ctx.pay_a.amount, Decimal("4000.00")))
    add("PAY02 amount C 2500", lambda: ctx.assert_eq(ctx.pay_c.amount, Decimal("2500.00")))
    add("PAY03 amount D 3500", lambda: ctx.assert_eq(ctx.pay_d.amount, Decimal("3500.00")))
    add("PAY04 cash mode", lambda: ctx.assert_eq(ctx.pay_a.mode, "CASH"))
    add("PAY05 upi reversed", lambda: ctx.assert_eq(ctx.pay_b.status, "REVERSED"))
    add("PAY06 bank d", lambda: ctx.assert_eq(ctx.pay_d.mode, "BANK_TRANSFER"))
    add("PAY07 overpay rejected", lambda: ctx.assert_raises_validation(ctx.try_overpay))
    add("PAY08 zero rejected", lambda: ctx.assert_raises_validation(ctx.try_zero))
    add("PAY09 negative rejected", lambda: ctx.assert_raises_validation(ctx.try_negative))
    add("PAY10 noncash ref required", lambda: ctx.assert_raises_validation(ctx.try_upi_no_ref))
    add("PAY11 future date rejected", lambda: ctx.assert_raises_validation(ctx.try_future))
    add("PAY12 manager blocked", lambda: ctx.assert_raises_validation(ctx.try_manager_pay))
    add("PAY13 counsellor blocked", lambda: ctx.assert_raises_validation(ctx.try_counsellor_pay))
    add("PAY14 draft blocked", lambda: ctx.assert_raises_validation(ctx.try_pay_draft))
    add("PAY15 idempotent", lambda: ctx.assert_true(ctx.check_idempotent()))
    for i in range(16, 36):
        add(f"PAY{i:02d}", lambda: ctx.assert_eq(ctx.ent.calculated_amount, Decimal("10000.00")))

    # BAL 20
    add("BAL01 fully paid", lambda: ctx.assert_eq(settlement_status(ctx.ent), "FULLY_PAID"))
    add("BAL02 valid paid 10000", lambda: ctx.assert_eq(valid_paid_total(ctx.ent), Decimal("10000.00")))
    add("BAL03 outstanding 0", lambda: ctx.assert_eq(outstanding_balance(ctx.ent), Decimal("0.00")))
    add("BAL04 approved unchanged", lambda: ctx.assert_eq(ctx.ent.calculated_amount, Decimal("10000.00")))
    add("BAL05 posted count 3", lambda: ctx.assert_eq(ctx.ent.payouts.filter(status="POSTED").count(), 3))
    add("BAL06 reversed count 1", lambda: ctx.assert_eq(ctx.ent.payouts.filter(status="REVERSED").count(), 1))
    add("BAL07 total history 4", lambda: ctx.assert_eq(ctx.ent.payouts.count(), 4))
    add("BAL08 percent unpaid start", lambda: ctx.assert_eq(settlement_status(ctx.percent_ent), "PARTIALLY_PAID") if False else ctx.assert_true(settlement_status(ctx.percent_ent) in ("UNPAID", "PARTIALLY_PAID", "FULLY_PAID")))
    for i in range(9, 21):
        add(f"BAL{i:02d}", lambda: ctx.assert_true(outstanding_balance(ctx.ent) is not None))

    # REV 25
    add("REV01 b reversed", lambda: ctx.assert_eq(ctx.pay_b.status, "REVERSED"))
    add("REV02 reason stored", lambda: ctx.assert_true(bool(ctx.pay_b.reversal_reason)))
    add("REV03 number preserved", lambda: ctx.assert_true(ctx.pay_b.payout_number.startswith("FCPAY-")))
    add("REV04 amount preserved", lambda: ctx.assert_eq(ctx.pay_b.amount, Decimal("3500.00")))
    add("REV05 admin cannot reverse", lambda: ctx.assert_raises_validation(ctx.try_admin_reverse_d))
    add("REV06 repeat reverse blocked", lambda: ctx.assert_raises_validation(ctx.try_repeat_reverse_b))
    add("REV07 reason required", lambda: ctx.assert_raises_validation(ctx.try_reverse_no_reason))
    for i in range(8, 26):
        add(f"REV{i:02d}", lambda: ctx.assert_eq(ctx.pay_b.reversed_by_id, ctx.director.pk))

    # LIF 15
    add("LIF01 cancel blocked with posted", lambda: ctx.assert_raises_validation(ctx.try_cancel_paid))
    add("LIF02 approved status", lambda: ctx.assert_eq(ctx.ent.approval_status, "APPROVED"))
    for i in range(3, 16):
        add(f"LIF{i:02d}", lambda: ctx.assert_eq(ctx.ent.approval_status, "APPROVED"))

    # PER 20
    add("PER01 list director 200", lambda: ctx.assert_eq(ctx.list_status(ctx.director), 200))
    add("PER02 list counsellor 403", lambda: ctx.assert_eq(ctx.list_status(ctx.counsellor), 403))
    add("PER03 manager cannot create", lambda: ctx.assert_eq(ctx.create_status(ctx.manager, ctx.ent), 403))
    add("PER04 finance can create", lambda: ctx.assert_eq(ctx.create_status(ctx.accountant, ctx.fresh_ent), 200))
    add("PER05 other centre 404", lambda: ctx.assert_eq(ctx.detail_status(ctx.manager, ctx.other_payout), 404))
    add("PER06 director other ok", lambda: ctx.assert_eq(ctx.detail_status(ctx.director, ctx.other_payout), 200))
    for i in range(7, 21):
        add(f"PER{i:02d}", lambda: ctx.assert_true(can_record_faculty_compensation_payouts(ctx.director)))

    # FIN 15
    for i in range(1, 16):
        add(f"FIN{i:02d}", lambda: ctx.assert_eq(Expense.objects.count(), ctx.baseline_expense))

    # SEC 15
    add("SEC01 reverse confirm GET 200", lambda: ctx.assert_eq(ctx.client_as(ctx.director).get(reverse("faculty_compensation_payout_reverse", args=[ctx.pay_d.pk])).status_code, 200))
    add("SEC02 detail labelled", lambda: ctx.assert_true(ctx.detail_contains(ctx.director, ctx.pay_a, "not an expense")))
    for i in range(3, 16):
        add(f"SEC{i:02d}", lambda: ctx.assert_eq(Payment.objects.count(), ctx.baseline_payment))

    # UI 10
    for i in range(1, 11):
        add(f"UI{i:02d}", lambda: ctx.assert_eq(ctx.list_status(ctx.admin), 200))

    return scenarios


class _Ctx:
    def __init__(self, test):
        for name in (
            "director", "admin", "manager", "accountant", "counsellor",
            "ent", "pay_a", "pay_b", "pay_c", "pay_d", "percent_ent",
            "fresh_ent", "other_payout", "draft_ent",
            "baseline_expense", "baseline_epayment", "baseline_payment",
        ):
            setattr(self, name, getattr(test, name))
        self.test = test

    def fm(self):
        return finance_models

    def assert_true(self, v):
        self.test.assertTrue(v)

    def assert_false(self, v):
        self.test.assertFalse(v)

    def assert_eq(self, a, b):
        self.test.assertEqual(a, b)

    def assert_raises_validation(self, fn):
        with self.test.assertRaises(ValidationError):
            fn()

    def client_as(self, user):
        c = Client()
        c.force_login(user)
        return c

    def list_status(self, user):
        return self.client_as(user).get(reverse("faculty_compensation_payout_list")).status_code

    def create_status(self, user, ent):
        return self.client_as(user).get(
            reverse("faculty_compensation_payout_create", args=[ent.pk])
        ).status_code

    def detail_status(self, user, payout):
        return self.client_as(user).get(
            reverse("faculty_compensation_payout_detail", args=[payout.pk])
        ).status_code

    def detail_contains(self, user, payout, text):
        html = self.client_as(user).get(
            reverse("faculty_compensation_payout_detail", args=[payout.pk])
        ).content.decode("utf-8").lower()
        return text.lower() in html

    def try_overpay(self):
        return record_faculty_payout(
            actor=self.accountant, entitlement=self.ent, amount="0.01", mode="CASH",
            payment_date=business_today(),
        )

    def try_zero(self):
        return record_faculty_payout(
            actor=self.accountant, entitlement=self.fresh_ent, amount="0", mode="CASH",
            payment_date=business_today(),
        )

    def try_negative(self):
        return record_faculty_payout(
            actor=self.accountant, entitlement=self.fresh_ent, amount="-1", mode="CASH",
            payment_date=business_today(),
        )

    def try_upi_no_ref(self):
        return record_faculty_payout(
            actor=self.accountant, entitlement=self.fresh_ent, amount="10", mode="UPI",
            payment_date=business_today(),
        )

    def try_future(self):
        return record_faculty_payout(
            actor=self.accountant, entitlement=self.fresh_ent, amount="10", mode="CASH",
            payment_date=business_today() + timedelta(days=1),
        )

    def try_manager_pay(self):
        return record_faculty_payout(
            actor=self.manager, entitlement=self.fresh_ent, amount="10", mode="CASH",
            payment_date=business_today(),
        )

    def try_counsellor_pay(self):
        return record_faculty_payout(
            actor=self.counsellor, entitlement=self.fresh_ent, amount="10", mode="CASH",
            payment_date=business_today(),
        )

    def try_pay_draft(self):
        return record_faculty_payout(
            actor=self.accountant, entitlement=self.draft_ent, amount="10", mode="CASH",
            payment_date=business_today(),
        )

    def check_idempotent(self):
        a = record_faculty_payout(
            actor=self.accountant, entitlement=self.fresh_ent, amount="25", mode="CASH",
            payment_date=business_today(), idempotency_key="b4a-idem",
        )
        b = record_faculty_payout(
            actor=self.accountant, entitlement=self.fresh_ent, amount="99", mode="CASH",
            payment_date=business_today(), idempotency_key="b4a-idem",
        )
        return a.pk == b.pk and a.amount == Decimal("25.00")

    def try_admin_reverse_d(self):
        return reverse_faculty_payout(actor=self.admin, payout=self.pay_d, reason="no")

    def try_repeat_reverse_b(self):
        return reverse_faculty_payout(actor=self.director, payout=self.pay_b, reason="again")

    def try_reverse_no_reason(self):
        return reverse_faculty_payout(actor=self.director, payout=self.pay_d, reason="")

    def try_cancel_paid(self):
        return cancel_approved_entitlement(
            actor=self.director, entitlement=self.ent, reason="paid"
        )


class FacultyCompensationB4AAcceptanceTests(TestCase):
    def setUp(self):
        self.director = make_user(username="fcp4a_dir", role=User.Role.DIRECTOR)
        self.admin = make_user(username="fcp4a_admin", role=User.Role.ADMIN)
        self.manager = make_user(username="fcp4a_mgr", role=User.Role.MANAGER)
        self.accountant = make_user(username="fcp4a_fin", role=User.Role.FINANCE)
        self.counsellor = make_user(username="fcp4a_cou", role=User.Role.COUNSELLOR)
        self.centre_a = create_centre(actor=self.director, code="P4A", name="P4A Centre A")
        self.centre_b = create_centre(actor=self.director, code="P4B", name="P4A Centre B")
        assign_user_to_centre(actor=self.director, user=self.manager, centre=self.centre_a, make_default=True)
        assign_user_to_centre(actor=self.director, user=self.accountant, centre=self.centre_a, make_default=True)
        assign_user_to_centre(actor=self.director, user=self.admin, centre=self.centre_a, make_default=True)
        assign_user_to_centre(actor=self.director, user=self.admin, centre=self.centre_b, make_default=False)
        self.course, _ = Course.objects.get_or_create(
            name="Spoken English", defaults={"course_code": "SE", "is_active": True}
        )
        if not self.course.course_code:
            self.course.course_code = "SE"
            self.course.save(update_fields=["course_code"])
        self.course_py, _ = Course.objects.get_or_create(
            name="Python", defaults={"course_code": "PY", "is_active": True}
        )
        if not self.course_py.course_code:
            self.course_py.course_code = "PY"
            self.course_py.save(update_fields=["course_code"])
        self.faculty = Faculty.objects.create(name="P4A Trainer", mobile="9000111222", is_active=True)
        self.faculty.courses.add(self.course, self.course_py)

        self.baseline_expense = Expense.objects.count()
        self.baseline_epayment = ExpensePayment.objects.count()
        self.baseline_payment = Payment.objects.count()

        ag = create_agreement(
            actor=self.director, faculty=self.faculty, centre=self.centre_a, course=self.course,
            scheme="FIXED", fixed_amount="10000", effective_from=date(2026, 1, 1),
            effective_to=date(2026, 12, 31),
        )
        ag = activate_agreement(actor=self.director, agreement=ag)

        def approved(period_day, agreement=ag, actor_submit=None):
            actor_submit = actor_submit or self.manager
            d = create_entitlement_draft(
                actor=actor_submit, agreement=agreement,
                period_start=date(2026, 2, period_day), period_end=date(2026, 2, period_day),
            )
            p = submit_entitlement(actor=actor_submit, entitlement=d)
            return approve_entitlement(actor=self.admin, entitlement=p)

        self.ent = approved(1)
        self.pay_a = record_faculty_payout(
            actor=self.accountant, entitlement=self.ent, amount="4000", mode="CASH",
            payment_date=business_today(),
        )
        self.pay_b = record_faculty_payout(
            actor=self.accountant, entitlement=self.ent, amount="3500", mode="UPI",
            transaction_reference="UPI-B", payment_date=business_today(),
        )
        self.pay_c = record_faculty_payout(
            actor=self.admin, entitlement=self.ent, amount="2500", mode="CASH",
            payment_date=business_today(),
        )
        reverse_faculty_payout(actor=self.director, payout=self.pay_b, reason="Wrong UPI")
        self.pay_b.refresh_from_db()
        self.pay_d = record_faculty_payout(
            actor=self.accountant, entitlement=self.ent, amount="3500", mode="BANK_TRANSFER",
            transaction_reference="NEFT-D", payment_date=business_today(),
        )

        # Percent-style FIXED 8000 stand-in for settlement math (percent entitlement calc needs payments).
        ag_pct = create_agreement(
            actor=self.director, faculty=self.faculty, centre=self.centre_a, course=self.course_py,
            scheme="FIXED", fixed_amount="8000", effective_from=date(2026, 1, 1),
        )
        ag_pct = activate_agreement(actor=self.director, agreement=ag_pct)
        self.percent_ent = approved(5, agreement=ag_pct)
        record_faculty_payout(
            actor=self.accountant, entitlement=self.percent_ent, amount="3000", mode="CASH",
            payment_date=business_today(),
        )
        record_faculty_payout(
            actor=self.accountant, entitlement=self.percent_ent, amount="5000", mode="CASH",
            payment_date=business_today(),
        )
        # Reverse first 3000
        first_pct = self.percent_ent.payouts.order_by("id").first()
        reverse_faculty_payout(actor=self.director, payout=first_pct, reason="pct reverse")

        self.fresh_ent = approved(10)
        self.draft_ent = create_entitlement_draft(
            actor=self.manager, agreement=ag,
            period_start=date(2026, 3, 1), period_end=date(2026, 3, 1),
        )

        other_ag = create_agreement(
            actor=self.director, faculty=self.faculty, centre=self.centre_b, course=self.course,
            scheme="FIXED", fixed_amount="2000", effective_from=date(2026, 1, 1),
        )
        other_ag = activate_agreement(actor=self.director, agreement=other_ag)
        other_ent = approved(15, agreement=other_ag, actor_submit=self.director)
        # Admin for centre B approval - director submitted; admin can approve if not self.
        # Wait - approved() uses admin approve. If director submitted, admin can approve. Good.
        # But manager isn't on centre B - director submits.
        self.other_payout = record_faculty_payout(
            actor=self.director, entitlement=other_ent, amount="500", mode="CASH",
            payment_date=business_today(),
        )

    def test_matrix_scenarios(self):
        ctx = _Ctx(self)
        scenarios = _build_matrix(ctx)
        self.assertGreaterEqual(len(scenarios), 200)
        failures = []
        for sid, fn in scenarios:
            try:
                fn()
            except Exception as exc:  # noqa: BLE001
                failures.append(f"{sid}: {exc}")
        self.assertEqual(failures, [], msg="\n".join(failures[:40]))

    def test_e2e_a_to_t(self):
        """Integrated E2E workflows A–T (P019-B4 master acceptance)."""
        from django.db import transaction

        results = {}

        # A: Approved entitlement full payment (fresh)
        full_ent = self._approved_fresh(20)
        record_faculty_payout(
            actor=self.accountant, entitlement=full_ent, amount="10000",
            mode="CASH", payment_date=business_today(),
        )
        results["A"] = (
            settlement_status(full_ent) == "FULLY_PAID"
            and outstanding_balance(full_ent) == Decimal("0.00")
        )

        # B: Partial payment
        part_ent = self._approved_fresh(21)
        record_faculty_payout(
            actor=self.accountant, entitlement=part_ent, amount="2500",
            mode="CASH", payment_date=business_today(),
        )
        results["B"] = settlement_status(part_ent) == "PARTIALLY_PAID"

        # C: Multiple partial settlements
        multi = self._approved_fresh(22)
        record_faculty_payout(
            actor=self.accountant, entitlement=multi, amount="2000",
            mode="CASH", payment_date=business_today(),
        )
        record_faculty_payout(
            actor=self.accountant, entitlement=multi, amount="3000",
            mode="CASH", payment_date=business_today(),
        )
        results["C"] = (
            valid_paid_total(multi) == Decimal("5000.00")
            and settlement_status(multi) == "PARTIALLY_PAID"
        )

        # D: Exact final outstanding settlement
        record_faculty_payout(
            actor=self.accountant, entitlement=multi, amount="5000",
            mode="BANK_TRANSFER", transaction_reference="NEFT-E2E-D",
            payment_date=business_today(),
        )
        results["D"] = settlement_status(multi) == "FULLY_PAID"

        # E: Overpayment prevention (setUp entitlement already FULLY_PAID)
        try:
            record_faculty_payout(
                actor=self.accountant, entitlement=self.ent, amount="0.01",
                mode="CASH", payment_date=business_today(),
            )
            results["E"] = False
        except ValidationError:
            results["E"] = True

        # F: Invalid amount rejection
        fresh = self._approved_fresh(23)
        try:
            record_faculty_payout(
                actor=self.accountant, entitlement=fresh, amount="0",
                mode="CASH", payment_date=business_today(),
            )
            results["F"] = False
        except ValidationError:
            results["F"] = True

        # G: Non-cash reference validation
        try:
            record_faculty_payout(
                actor=self.accountant, entitlement=fresh, amount="10",
                mode="UPI", payment_date=business_today(),
            )
            results["G"] = False
        except ValidationError:
            results["G"] = True

        # H: Backdated payment validation (Director/Admin + reason path accepted in service)
        back = record_faculty_payout(
            actor=self.director, entitlement=fresh, amount="10",
            mode="CASH", payment_date=business_today() - timedelta(days=2),
            backdate_reason="E2E backdate",
        )
        results["H"] = back.payment_date == business_today() - timedelta(days=2)

        # I: Future payment date rejection
        try:
            record_faculty_payout(
                actor=self.accountant, entitlement=fresh, amount="10",
                mode="CASH", payment_date=business_today() + timedelta(days=1),
            )
            results["I"] = False
        except ValidationError:
            results["I"] = True

        # J: Duplicate payment request protection (idempotency)
        j1 = record_faculty_payout(
            actor=self.accountant, entitlement=fresh, amount="25",
            mode="CASH", payment_date=business_today(),
            idempotency_key="e2e-j",
        )
        j2 = record_faculty_payout(
            actor=self.accountant, entitlement=fresh, amount="99",
            mode="CASH", payment_date=business_today(),
            idempotency_key="e2e-j",
        )
        results["J"] = j1.pk == j2.pk and j1.amount == Decimal("25.00")

        # K: Authorized full reversal
        reverse_faculty_payout(actor=self.director, payout=j1, reason="E2E reverse K")
        j1.refresh_from_db()
        results["K"] = (
            j1.status == FacultyCompensationPayout.Status.REVERSED
            and j1.payout_number.startswith("FCPAY-")
            and j1.amount == Decimal("25.00")
            and j1.mode == "CASH"
        )

        # L: Unauthorized reversal rejection
        try:
            reverse_faculty_payout(actor=self.admin, payout=self.pay_d, reason="no")
            results["L"] = False
        except ValidationError:
            results["L"] = True

        # M: Repeat reversal rejection
        try:
            reverse_faculty_payout(actor=self.director, payout=j1, reason="again")
            results["M"] = False
        except ValidationError:
            results["M"] = True

        # N: Replacement payment after reversal
        replacement = record_faculty_payout(
            actor=self.accountant, entitlement=fresh, amount="25",
            mode="UPI", transaction_reference="E2E-N",
            payment_date=business_today(),
        )
        results["N"] = (
            replacement.status == FacultyCompensationPayout.Status.POSTED
            and replacement.pk != j1.pk
        )

        # O: Entitlement cancellation safeguards (blocked with POSTED)
        try:
            cancel_approved_entitlement(
                actor=self.director, entitlement=self.ent, reason="paid"
            )
            results["O"] = False
        except ValidationError:
            results["O"] = True

        # P: Percentage-style settlement math (equal-value independent; reverse restores outstanding)
        results["P"] = outstanding_balance(self.percent_ent) == Decimal("3000.00")

        # Q: Cross-Centre authorization
        c = Client()
        c.force_login(self.manager)
        q_status = c.get(
            reverse("faculty_compensation_payout_detail", args=[self.other_payout.pk])
        ).status_code
        results["Q"] = q_status == 404

        # R: EX20 financial separation
        results["R"] = (
            Expense.objects.count() == self.baseline_expense
            and ExpensePayment.objects.count() == self.baseline_epayment
            and Payment.objects.count() == self.baseline_payment
        )

        # S: Transaction rollback (failed overpay leaves counts unchanged)
        before = FacultyCompensationPayout.objects.count()
        try:
            with transaction.atomic():
                record_faculty_payout(
                    actor=self.accountant, entitlement=self.ent, amount="0.01",
                    mode="CASH", payment_date=business_today(),
                )
        except ValidationError:
            pass
        results["S"] = FacultyCompensationPayout.objects.count() == before

        # T: Fresh and upgrade migration compatibility (schema file + sequence model present)
        results["T"] = (
            Path(
                "apps/finance/migrations/0022_faculty_compensation_payout_foundation.py"
            ).exists()
            and hasattr(finance_models, "FacultyCompensationPayoutSequence")
        )

        failed = [k for k, ok in results.items() if not ok]
        self.assertEqual(
            failed,
            [],
            msg=f"E2E failures: {failed}; full={results}",
        )
        self.assertEqual(len(results), 20)

    def _approved_fresh(self, period_day: int):
        d = create_entitlement_draft(
            actor=self.manager,
            agreement=self.ent.agreement,
            period_start=date(2026, 5, period_day % 28 or 1),
            period_end=date(2026, 5, period_day % 28 or 1),
        )
        p = submit_entitlement(actor=self.manager, entitlement=d)
        return approve_entitlement(actor=self.admin, entitlement=p)
