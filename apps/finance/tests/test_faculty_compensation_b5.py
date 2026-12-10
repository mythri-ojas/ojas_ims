"""P019-B5 faculty compensation register and financial reports."""

from datetime import date, datetime, time, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from django.core.exceptions import ValidationError
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import User
from apps.batches.models import Batch
from apps.core.centre_memberships import assign_user_to_centre
from apps.core.centres import create_centre
from apps.courses.models import Course
from apps.enquiries.tests.factories import make_user
from apps.faculty.models import Faculty
from apps.finance.expense_report_periods import resolve_report_period
from apps.finance.faculty_compensation_agreements import (
    activate_agreement,
    business_today,
    create_agreement,
)
from apps.finance.faculty_compensation_entitlements import (
    approve_entitlement,
    create_entitlement_draft,
    submit_entitlement,
)
from apps.finance.faculty_compensation_payouts import (
    record_faculty_payout,
    reverse_faculty_payout,
)
from apps.finance.faculty_compensation_reports import (
    HISTORICAL_AS_OF_OUTSTANDING_SUPPORTED,
    annotate_entitlement_money,
    batch_contribution_report,
    current_approved_obligations,
    financial_overview,
    monthly_analysis,
    outstanding_payables_queryset,
    payout_activity_for_period,
)
from apps.admissions.models import Admission
from apps.admissions.services import save_new_admission
from apps.finance.models import Expense, ExpensePayment, FacultyCompensationPayout, Payment
from common.choices import AdmissionStatus, BatchStatus, PaymentMode, PaymentStatus
from common.permissions import can_view_faculty_compensation_reports


IST = ZoneInfo("Asia/Kolkata")


class FacultyCompensationB5Base(TestCase):
    def setUp(self):
        self.director = make_user(username="fc5_dir", role=User.Role.DIRECTOR)
        self.admin = make_user(username="fc5_admin", role=User.Role.ADMIN)
        self.manager = make_user(username="fc5_mgr", role=User.Role.MANAGER)
        self.accountant = make_user(username="fc5_fin", role=User.Role.FINANCE)
        self.counsellor = make_user(username="fc5_cou", role=User.Role.COUNSELLOR)
        self.centre_a = create_centre(actor=self.director, code="F5A", name="F5 Centre A")
        self.centre_b = create_centre(actor=self.director, code="F5B", name="F5 Centre B")
        for u in (self.manager, self.accountant, self.admin):
            assign_user_to_centre(
                actor=self.director, user=u, centre=self.centre_a, make_default=True
            )
        self.course, _ = Course.objects.get_or_create(
            name="Spoken English", defaults={"course_code": "SE", "is_active": True}
        )
        if not self.course.course_code:
            self.course.course_code = "SE"
            self.course.save(update_fields=["course_code"])

    def _faculty(self, name, mobile):
        fac = Faculty.objects.create(name=name, mobile=mobile, is_active=True)
        fac.courses.add(self.course)
        return fac

    def _agreement(self, faculty, amount="10000", centre=None):
        centre = centre or self.centre_a
        key = (faculty.pk, centre.pk, str(amount))
        cache = getattr(self, "_agreement_cache", None)
        if cache is None:
            self._agreement_cache = {}
            cache = self._agreement_cache
        if key in cache:
            return cache[key]
        ag = create_agreement(
            actor=self.director,
            faculty=faculty,
            centre=centre,
            course=self.course,
            scheme="FIXED",
            fixed_amount=amount,
            effective_from=date(2026, 1, 1),
            effective_to=date(2026, 12, 31),
        )
        ag = activate_agreement(actor=self.director, agreement=ag)
        cache[key] = ag
        return ag

    def _approved(self, faculty, amount="10000", period_day=1, centre=None, batch=None):
        ag = self._agreement(faculty, amount=amount, centre=centre)
        draft = create_entitlement_draft(
            actor=self.manager,
            agreement=ag,
            period_start=date(2026, 2, period_day),
            period_end=date(2026, 2, period_day),
            batch=batch,
        )
        pending = submit_entitlement(actor=self.manager, entitlement=draft)
        return approve_entitlement(actor=self.admin, entitlement=pending)

    def _batch(self, faculty, number="F5BATCH01"):
        return Batch.objects.create(
            batch_number=number,
            course=self.course,
            faculty=faculty,
            start_date=date(2026, 1, 1),
            end_date=date(2026, 6, 30),
            start_time=time(10, 0),
            end_time=time(12, 0),
            status=BatchStatus.SCHEDULED,
            created_by=self.director,
        )


class FacultyCompensationB5ReportTests(FacultyCompensationB5Base):
    def test_mandatory_financial_reconciliation(self):
        fa = self._faculty("Fac A", "9000000001")
        fb = self._faculty("Fac B", "9000000002")
        fc = self._faculty("Fac C", "9000000003")
        fd = self._faculty("Fac D", "9000000004")
        ea = self._approved(fa, "10000", 1)
        eb = self._approved(fb, "15000", 2)
        ec = self._approved(fc, "8000", 3)
        ed = self._approved(fd, "12000", 4)
        record_faculty_payout(
            actor=self.accountant, entitlement=ea, amount="6000",
            mode="CASH", payment_date=business_today(),
        )
        pb = record_faculty_payout(
            actor=self.accountant, entitlement=eb, amount="15000",
            mode="CASH", payment_date=business_today(),
        )
        record_faculty_payout(
            actor=self.accountant, entitlement=ec, amount="3000",
            mode="CASH", payment_date=business_today(),
        )
        snap = current_approved_obligations(self.director)
        self.assertEqual(snap.approved_amount, Decimal("45000.00"))
        self.assertEqual(snap.valid_paid_amount, Decimal("24000.00"))
        self.assertEqual(snap.outstanding_amount, Decimal("21000.00"))
        self.assertEqual(snap.outstanding_entitlement_count, 3)
        self.assertEqual(snap.fully_paid_count, 1)
        reverse_faculty_payout(actor=self.director, payout=pb, reason="B reverse")
        snap2 = current_approved_obligations(self.director)
        self.assertEqual(snap2.approved_amount, Decimal("45000.00"))
        self.assertEqual(snap2.valid_paid_amount, Decimal("9000.00"))
        self.assertEqual(snap2.outstanding_amount, Decimal("36000.00"))
        self.assertEqual(snap2.outstanding_entitlement_count, 4)
        self.assertEqual(snap2.fully_paid_count, 0)
        self.assertEqual(Expense.objects.count(), 0)
        self.assertEqual(ExpensePayment.objects.count(), 0)

    def test_cross_month_reversal(self):
        fac = self._faculty("Cross M", "9000000010")
        ent = self._approved(fac, "10000", 10)
        nov = date(2026, 11, 15)
        payout = record_faculty_payout(
            actor=self.director, entitlement=ent, amount="10000",
            mode="CASH", payment_date=nov,
            backdate_reason="Nov payout for cross-month test",
        )
        # Force reverse timestamp into December IST.
        dec_dt = timezone.make_aware(datetime(2026, 12, 5, 12, 0), IST)
        reverse_faculty_payout(actor=self.director, payout=payout, reason="Dec reverse")
        FacultyCompensationPayout.objects.filter(pk=payout.pk).update(reversed_at=dec_dt)
        payout.refresh_from_db()
        nov_period = resolve_report_period(
            preset="CUSTOM", start=date(2026, 11, 1), end=date(2026, 11, 30)
        )
        dec_period = resolve_report_period(
            preset="CUSTOM", start=date(2026, 12, 1), end=date(2026, 12, 31)
        )
        nov_act = payout_activity_for_period(self.director, nov_period)
        dec_act = payout_activity_for_period(self.director, dec_period)
        self.assertEqual(nov_act.gross_recorded_amount, Decimal("10000.00"))
        self.assertEqual(nov_act.valid_posted_amount, Decimal("0.00"))
        self.assertEqual(dec_act.reversal_adjustment_amount, Decimal("10000.00"))
        self.assertEqual(dec_act.net_adjusted_amount, Decimal("-10000.00"))
        snap = current_approved_obligations(self.director)
        self.assertEqual(snap.outstanding_amount, Decimal("10000.00"))

    def test_join_multiplication_equal_values(self):
        fac = self._faculty("Equal Fac", "9000000020")
        e1 = self._approved(fac, "5000", 11)
        e2 = self._approved(fac, "5000", 12)
        record_faculty_payout(
            actor=self.accountant, entitlement=e1, amount="2000",
            mode="CASH", payment_date=business_today(),
        )
        record_faculty_payout(
            actor=self.accountant, entitlement=e1, amount="2000",
            mode="CASH", payment_date=business_today(),
        )
        record_faculty_payout(
            actor=self.accountant, entitlement=e2, amount="2000",
            mode="UPI", transaction_reference="EQ-1", payment_date=business_today(),
        )
        snap = current_approved_obligations(self.director)
        self.assertEqual(snap.approved_amount, Decimal("10000.00"))
        self.assertEqual(snap.valid_paid_amount, Decimal("6000.00"))
        annotated = annotate_entitlement_money(
            type(e1).objects.filter(pk__in=[e1.pk, e2.pk])
        )
        self.assertEqual(annotated.count(), 2)

    def test_batch_contribution_and_unavailable(self):
        fac = self._faculty("Contrib Fac", "9000000030")
        batch = self._batch(fac)
        ent = self._approved(fac, "20000", 15, batch=batch)
        record_faculty_payout(
            actor=self.accountant, entitlement=ent, amount="12000",
            mode="CASH", payment_date=business_today(),
        )
        admission = Admission(
            student_name="Student F5 Contrib",
            mobile="9876500055",
            course=self.course,
            batch=batch,
            admission_date=business_today(),
            agreed_fee=Decimal("50000.00"),
            status=AdmissionStatus.ACTIVE,
            created_by=self.director,
            updated_by=self.director,
        )
        admission = save_new_admission(admission)
        Payment.objects.create(
            payment_number="PAY-TEST-F5-1",
            admission=admission,
            amount=Decimal("50000.00"),
            payment_date=business_today(),
            mode=PaymentMode.CASH,
            status=PaymentStatus.POSTED,
            batch_at_payment=batch,
            collected_by=self.accountant,
        )
        period = resolve_report_period(preset="THIS_MONTH")
        result = batch_contribution_report(
            self.director, batch_id=batch.pk, period=period
        )
        self.assertTrue(result.available)
        self.assertEqual(result.student_collections, Decimal("50000.00"))
        self.assertEqual(result.approved_faculty_obligations, Decimal("20000.00"))
        self.assertEqual(result.valid_faculty_payouts, Decimal("12000.00"))
        self.assertEqual(result.obligation_based_contribution, Decimal("30000.00"))
        self.assertEqual(result.recorded_collections_less_payouts, Decimal("38000.00"))
        self.assertEqual(result.faculty_outstanding, Decimal("8000.00"))
        self.assertIn("not net profit", result.label.lower())
        denied = batch_contribution_report(
            self.counsellor, batch_id=batch.pk, period=period
        )
        self.assertFalse(denied.available)

    def test_historical_as_of_deferred(self):
        self.assertFalse(HISTORICAL_AS_OF_OUTSTANDING_SUPPORTED)

    def test_views_and_permissions(self):
        fac = self._faculty("View Fac", "9000000040")
        ent = self._approved(fac, "1000", 20)
        record_faculty_payout(
            actor=self.accountant, entitlement=ent, amount="400",
            mode="CASH", payment_date=business_today(),
        )
        self.assertTrue(can_view_faculty_compensation_reports(self.manager))
        self.assertFalse(can_view_faculty_compensation_reports(self.counsellor))
        c = Client()
        c.force_login(self.manager)
        self.assertEqual(c.get(reverse("faculty_compensation_reports")).status_code, 200)
        self.assertEqual(
            c.get(reverse("faculty_compensation_outstanding_list")).status_code, 200
        )
        self.assertEqual(
            c.get(reverse("faculty_compensation_entitlement_list")).status_code, 200
        )
        c.force_login(self.counsellor)
        self.assertEqual(c.get(reverse("faculty_compensation_reports")).status_code, 403)
        # GET must not create payouts
        before = FacultyCompensationPayout.objects.count()
        c.force_login(self.director)
        c.get(reverse("faculty_compensation_reports"))
        self.assertEqual(FacultyCompensationPayout.objects.count(), before)

    def test_outstanding_register_excludes_fully_paid(self):
        fac = self._faculty("Out Fac", "9000000050")
        full = self._approved(fac, "2000", 21)
        partial = self._approved(fac, "2000", 22)
        record_faculty_payout(
            actor=self.accountant, entitlement=full, amount="2000",
            mode="CASH", payment_date=business_today(),
        )
        record_faculty_payout(
            actor=self.accountant, entitlement=partial, amount="500",
            mode="CASH", payment_date=business_today(),
        )
        qs = outstanding_payables_queryset(self.director)
        ids = set(qs.values_list("pk", flat=True))
        self.assertNotIn(full.pk, ids)
        self.assertIn(partial.pk, ids)
