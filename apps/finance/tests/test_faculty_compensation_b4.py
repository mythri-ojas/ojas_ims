"""P019-B4 Faculty Compensation payouts and reversals."""

from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import User
from apps.core.centre_memberships import assign_user_to_centre
from apps.core.centres import create_centre
from apps.courses.models import Course
from apps.enquiries.tests.factories import make_user
from apps.faculty.models import Faculty
from apps.finance.faculty_compensation_agreements import (
    activate_agreement,
    create_agreement,
    business_today,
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
from apps.finance.models import (
    Expense,
    ExpensePayment,
    FacultyCompensationPayout,
    FacultyCompensationPayoutSequence,
    Payment,
)


class FacultyCompensationB4Base(TestCase):
    def setUp(self):
        self.director = make_user(username="fcp_dir", role=User.Role.DIRECTOR)
        self.admin = make_user(username="fcp_admin", role=User.Role.ADMIN)
        self.manager = make_user(username="fcp_mgr", role=User.Role.MANAGER)
        self.accountant = make_user(username="fcp_fin", role=User.Role.FINANCE)
        self.counsellor = make_user(username="fcp_cou", role=User.Role.COUNSELLOR)
        self.centre_a = create_centre(actor=self.director, code="FP1", name="FCP Centre A")
        self.centre_b = create_centre(actor=self.director, code="FP2", name="FCP Centre B")
        assign_user_to_centre(
            actor=self.director, user=self.manager, centre=self.centre_a, make_default=True
        )
        assign_user_to_centre(
            actor=self.director, user=self.accountant, centre=self.centre_a, make_default=True
        )
        assign_user_to_centre(
            actor=self.director, user=self.admin, centre=self.centre_a, make_default=True
        )
        self.course, _ = Course.objects.get_or_create(
            name="Spoken English", defaults={"course_code": "SE", "is_active": True}
        )
        if not self.course.course_code:
            self.course.course_code = "SE"
            self.course.save(update_fields=["course_code"])
        self.faculty = Faculty.objects.create(
            name="FCP Trainer", mobile="9000999001", is_active=True
        )
        self.faculty.courses.add(self.course)
        agreement = create_agreement(
            actor=self.director,
            faculty=self.faculty,
            centre=self.centre_a,
            course=self.course,
            scheme="FIXED",
            fixed_amount="10000.00",
            effective_from=date(2026, 1, 1),
            effective_to=date(2026, 12, 31),
        )
        self.agreement = activate_agreement(actor=self.director, agreement=agreement)

    def _approved(self, *, amount="10000.00", period_offset=0, course=None, centre=None):
        course = course or self.course
        centre = centre or self.centre_a
        start = date(2026, 2, 1) + timedelta(days=period_offset)
        if course == self.course and centre == self.centre_a and amount == "10000.00":
            ag = self.agreement
        else:
            self.faculty.courses.add(course)
            ag = create_agreement(
                actor=self.director,
                faculty=self.faculty,
                centre=centre,
                course=course,
                scheme="FIXED",
                fixed_amount=amount,
                effective_from=date(2026, 1, 1),
                effective_to=date(2026, 12, 31),
            )
            ag = activate_agreement(actor=self.director, agreement=ag)
        draft = create_entitlement_draft(
            actor=self.manager,
            agreement=ag,
            period_start=start,
            period_end=start,
        )
        pending = submit_entitlement(actor=self.manager, entitlement=draft)
        return approve_entitlement(actor=self.admin, entitlement=pending)


class FacultyCompensationPayoutServiceTests(FacultyCompensationB4Base):
    def test_mandatory_reconciliation_scenario(self):
        ent = self._approved()
        self.assertEqual(outstanding_balance(ent), Decimal("10000.00"))
        self.assertEqual(settlement_status(ent), "UNPAID")

        a = record_faculty_payout(
            actor=self.accountant,
            entitlement=ent,
            amount="4000.00",
            mode="CASH",
            payment_date=business_today(),
        )
        self.assertTrue(a.payout_number.startswith("FCPAY-"))
        self.assertEqual(valid_paid_total(ent), Decimal("4000.00"))
        self.assertEqual(outstanding_balance(ent), Decimal("6000.00"))

        b = record_faculty_payout(
            actor=self.accountant,
            entitlement=ent,
            amount="3500.00",
            mode="UPI",
            transaction_reference="UPI-B",
            payment_date=business_today(),
        )
        self.assertEqual(valid_paid_total(ent), Decimal("7500.00"))
        self.assertEqual(outstanding_balance(ent), Decimal("2500.00"))

        c = record_faculty_payout(
            actor=self.admin,
            entitlement=ent,
            amount="2500.00",
            mode="CASH",
            payment_date=business_today(),
        )
        self.assertEqual(valid_paid_total(ent), Decimal("10000.00"))
        self.assertEqual(outstanding_balance(ent), Decimal("0.00"))
        self.assertEqual(settlement_status(ent), "FULLY_PAID")

        with self.assertRaises(ValidationError):
            record_faculty_payout(
                actor=self.accountant,
                entitlement=ent,
                amount="0.01",
                mode="CASH",
                payment_date=business_today(),
            )

        reverse_faculty_payout(actor=self.director, payout=b, reason="Wrong UPI")
        self.assertEqual(valid_paid_total(ent), Decimal("6500.00"))
        self.assertEqual(outstanding_balance(ent), Decimal("3500.00"))
        self.assertEqual(settlement_status(ent), "PARTIALLY_PAID")

        d = record_faculty_payout(
            actor=self.accountant,
            entitlement=ent,
            amount="3500.00",
            mode="BANK_TRANSFER",
            transaction_reference="NEFT-D",
            payment_date=business_today(),
        )
        self.assertEqual(valid_paid_total(ent), Decimal("10000.00"))
        self.assertEqual(outstanding_balance(ent), Decimal("0.00"))
        self.assertEqual(settlement_status(ent), "FULLY_PAID")
        self.assertEqual(ent.payouts.count(), 4)
        self.assertEqual(
            ent.payouts.filter(status=FacultyCompensationPayout.Status.POSTED).count(), 3
        )
        self.assertEqual(
            ent.payouts.filter(status=FacultyCompensationPayout.Status.REVERSED).count(), 1
        )
        self.assertEqual({a.pk, b.pk, c.pk, d.pk}, set(ent.payouts.values_list("pk", flat=True)))

    def test_ex20_financial_separation(self):
        ent = self._approved(period_offset=10)
        before_e = Expense.objects.count()
        before_ep = ExpensePayment.objects.count()
        before_p = Payment.objects.count()
        record_faculty_payout(
            actor=self.accountant,
            entitlement=ent,
            amount="1000",
            mode="CASH",
            payment_date=business_today(),
        )
        self.assertEqual(Expense.objects.count(), before_e)
        self.assertEqual(ExpensePayment.objects.count(), before_ep)
        self.assertEqual(Payment.objects.count(), before_p)

    def test_permissions_and_idempotency(self):
        ent = self._approved(period_offset=20)
        with self.assertRaises(ValidationError):
            record_faculty_payout(
                actor=self.manager,
                entitlement=ent,
                amount="100",
                mode="CASH",
                payment_date=business_today(),
            )
        first = record_faculty_payout(
            actor=self.accountant,
            entitlement=ent,
            amount="100",
            mode="CASH",
            payment_date=business_today(),
            idempotency_key="fcp-idem-1",
        )
        second = record_faculty_payout(
            actor=self.accountant,
            entitlement=ent,
            amount="500",
            mode="CASH",
            payment_date=business_today(),
            idempotency_key="fcp-idem-1",
        )
        self.assertEqual(first.pk, second.pk)
        self.assertEqual(second.amount, Decimal("100.00"))
        with self.assertRaises(ValidationError):
            reverse_faculty_payout(actor=self.admin, payout=first, reason="no")
        reverse_faculty_payout(actor=self.director, payout=first, reason="fix")
        with self.assertRaises(ValidationError):
            reverse_faculty_payout(actor=self.director, payout=first, reason="again")

    def test_cancel_blocked_with_posted_payout(self):
        ent = self._approved(period_offset=30)
        record_faculty_payout(
            actor=self.accountant,
            entitlement=ent,
            amount="500",
            mode="CASH",
            payment_date=business_today(),
        )
        with self.assertRaises(ValidationError):
            cancel_approved_entitlement(
                actor=self.director, entitlement=ent, reason="cannot"
            )

    def test_non_cash_reference_and_future_date(self):
        ent = self._approved(period_offset=40)
        with self.assertRaises(ValidationError):
            record_faculty_payout(
                actor=self.accountant,
                entitlement=ent,
                amount="100",
                mode="UPI",
                payment_date=business_today(),
            )
        with self.assertRaises(ValidationError):
            record_faculty_payout(
                actor=self.accountant,
                entitlement=ent,
                amount="100",
                mode="CASH",
                payment_date=business_today() + timedelta(days=1),
            )

    def test_views(self):
        ent = self._approved(period_offset=50)
        self.client.force_login(self.accountant)
        create_url = reverse("faculty_compensation_payout_create", args=[ent.pk])
        self.assertEqual(self.client.get(create_url).status_code, 200)
        resp = self.client.post(
            create_url,
            {
                "amount": "2500.00",
                "mode": "CASH",
                "payment_date": business_today().isoformat(),
                "transaction_reference": "",
                "remarks": "",
                "backdate_reason": "",
                "idempotency_key": "view-pay-1",
            },
        )
        self.assertEqual(resp.status_code, 302)
        payout = FacultyCompensationPayout.objects.get(idempotency_key="view-pay-1")
        self.client.force_login(self.counsellor)
        self.assertEqual(
            self.client.get(reverse("faculty_compensation_payout_list")).status_code, 403
        )
        self.client.force_login(self.director)
        self.assertEqual(
            self.client.get(
                reverse("faculty_compensation_payout_detail", args=[payout.pk])
            ).status_code,
            200,
        )

    def test_migration_0022(self):
        self.assertTrue(
            Path(
                "apps/finance/migrations/0022_faculty_compensation_payout_foundation.py"
            ).exists()
        )
        self.assertTrue(FacultyCompensationPayoutSequence._meta.db_table)
