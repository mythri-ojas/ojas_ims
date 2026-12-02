"""P015-B4 controlled payment reversal tests."""

from datetime import timedelta
from decimal import Decimal
from unittest import mock

from django.contrib.admin.sites import site
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import User
from apps.admissions.services import cancel_admission
from apps.core.dashboard import build_dashboard_context
from apps.enquiries.tests.factories import make_course, make_user
from apps.finance.admin import PaymentAdmin
from apps.finance.models import FeeChangeRequest, Payment
from apps.finance.services import (
    admission_financial_summary,
    admission_has_financial_history,
    approve_fee_change_request,
    create_fee_change_request,
    net_paid,
    outstanding_balance,
    payment_status_for,
    record_payment,
    reverse_payment,
    todays_collection_summary,
    todays_gross_recorded_collections,
    todays_net_recorded_activity,
    todays_reversal_adjustments,
)
from apps.finance.tests.test_payment_core import make_admission
from common.choices import (
    AdmissionPaymentStatus,
    FeeChangeRequestStatus,
    PaymentMode,
    PaymentStatus,
)


class PaymentReversalWorkflowTests(TestCase):
    def setUp(self):
        self.director = make_user(username="rev_dir", role=User.Role.DIRECTOR)
        self.admin = make_user(username="rev_admin", role=User.Role.ADMIN)
        self.manager = make_user(username="rev_mgr", role=User.Role.MANAGER)
        self.finance = make_user(username="rev_fin", role=User.Role.FINANCE)
        self.counsellor = make_user(username="rev_cou", role=User.Role.COUNSELLOR)
        self.course = make_course(name="Reversal Course", course_code="RV")
        self.admission = make_admission(
            course=self.course,
            agreed_fee="15000.00",
            user=self.manager,
            student_name="Reversal Student",
            mobile="9876520001",
        )

    def _pay(self, amount, *, key, mode=PaymentMode.CASH, admission=None):
        return record_payment(
            admission=admission or self.admission,
            amount=amount,
            mode=mode,
            user=self.admin,
            idempotency_key=key,
            external_reference="" if mode == PaymentMode.CASH else f"REF-{key}",
        )

    def test_director_reversal_scenario_a(self):
        self._pay("5000.00", key="rev-a1")
        p2 = self._pay("3000.00", key="rev-a2")
        reverse_payment(
            payment=p2,
            user=self.director,
            reason="Duplicate installment entry",
        )
        self.admission.refresh_from_db()
        self.assertEqual(net_paid(self.admission), Decimal("5000.00"))
        self.assertEqual(outstanding_balance(self.admission), Decimal("10000.00"))
        self.assertEqual(
            payment_status_for(self.admission),
            AdmissionPaymentStatus.PARTIALLY_PAID,
        )
        p2.refresh_from_db()
        self.assertEqual(p2.status, PaymentStatus.REVERSED)
        self.assertEqual(p2.amount, Decimal("3000.00"))
        self.assertEqual(p2.reversed_by_id, self.director.pk)
        self.assertTrue(p2.reversed_at)
        self.assertIn("Duplicate", p2.reversal_reason)

    def test_fully_paid_to_partial_scenario_b(self):
        self._pay("10000.00", key="rev-b1")
        p2 = self._pay("5000.00", key="rev-b2")
        self.assertEqual(payment_status_for(self.admission), AdmissionPaymentStatus.FULLY_PAID)
        reverse_payment(payment=p2, user=self.director, reason="Wrong amount posted")
        self.assertEqual(net_paid(self.admission), Decimal("10000.00"))
        self.assertEqual(outstanding_balance(self.admission), Decimal("5000.00"))
        self.assertEqual(
            payment_status_for(self.admission),
            AdmissionPaymentStatus.PARTIALLY_PAID,
        )

    def test_only_payment_reversed_fee_edit_still_blocked(self):
        adm = make_admission(
            course=make_course(name="Only Pay", course_code="OP"),
            agreed_fee="5000.00",
            user=self.manager,
            mobile="9876520002",
        )
        pay = self._pay("5000.00", key="rev-c1", admission=adm)
        reverse_payment(payment=pay, user=self.director, reason="Posted against wrong student")
        self.assertEqual(net_paid(adm), Decimal("0.00"))
        self.assertEqual(payment_status_for(adm), AdmissionPaymentStatus.UNPAID)
        self.assertTrue(admission_has_financial_history(adm))
        self.client.force_login(self.manager)
        response = self.client.post(
            reverse("admission_update", kwargs={"pk": adm.pk}),
            {
                "student_name": adm.student_name,
                "mobile": adm.mobile,
                "batch": adm.batch_id,
                "admission_date": adm.admission_date.isoformat(),
                "agreed_fee": "4000.00",
                "remarks": "",
            },
        )
        self.assertEqual(response.status_code, 302)
        adm.refresh_from_db()
        self.assertEqual(adm.agreed_fee, Decimal("5000.00"))

    def test_unauthorized_roles_cannot_reverse(self):
        pay = self._pay("1000.00", key="rev-unauth")
        for user in (self.admin, self.manager, self.finance, self.counsellor):
            with self.assertRaises(Exception):
                reverse_payment(payment=pay, user=user, reason="Should fail")
            pay.refresh_from_db()
            self.assertEqual(pay.status, PaymentStatus.POSTED)

    def test_http_unauthorized_admin(self):
        pay = self._pay("1000.00", key="rev-http-admin")
        self.client.force_login(self.admin)
        response = self.client.post(
            reverse("reverse_payment", kwargs={"pk": pay.pk}),
            {
                "reversal_reason": "Not allowed",
                "confirm_erroneous_entry": "on",
            },
        )
        self.assertEqual(response.status_code, 403)
        pay.refresh_from_db()
        self.assertEqual(pay.status, PaymentStatus.POSTED)

    def test_missing_reason_rejected(self):
        pay = self._pay("1000.00", key="rev-reason")
        with self.assertRaises(Exception):
            reverse_payment(payment=pay, user=self.director, reason="   ")

    def test_duplicate_reversal_prevented(self):
        pay = self._pay("1000.00", key="rev-dup")
        reverse_payment(payment=pay, user=self.director, reason="First reverse")
        first_at = Payment.objects.get(pk=pay.pk).reversed_at
        with self.assertRaises(Exception):
            reverse_payment(payment=pay, user=self.director, reason="Second reverse")
        pay.refresh_from_db()
        self.assertEqual(pay.reversal_reason, "First reverse")
        self.assertEqual(pay.reversed_at, first_at)

    def test_originals_preserved(self):
        pay = self._pay("2500.00", key="rev-preserve", mode=PaymentMode.UPI)
        number = pay.payment_number
        amount = pay.amount
        date = pay.payment_date
        batch_id = pay.batch_at_payment_id
        mode = pay.mode
        ref = pay.external_reference
        reverse_payment(payment=pay, user=self.director, reason="Typo in reference")
        pay.refresh_from_db()
        self.assertEqual(pay.payment_number, number)
        self.assertEqual(pay.amount, amount)
        self.assertEqual(pay.payment_date, date)
        self.assertEqual(pay.batch_at_payment_id, batch_id)
        self.assertEqual(pay.mode, mode)
        self.assertEqual(pay.external_reference, ref)

    def test_reversal_metadata_immutable(self):
        pay = self._pay("1000.00", key="rev-meta")
        reverse_payment(payment=pay, user=self.director, reason="Original reason")
        pay.refresh_from_db()
        pay.reversal_reason = "Tampered"
        pay.status = PaymentStatus.POSTED
        pay.save()
        pay.refresh_from_db()
        self.assertEqual(pay.status, PaymentStatus.REVERSED)
        self.assertEqual(pay.reversal_reason, "Original reason")

    def test_cancel_still_blocked_after_reversal(self):
        pay = self._pay("1000.00", key="rev-cancel")
        reverse_payment(payment=pay, user=self.director, reason="Wrong entry")
        with self.assertRaises(Exception):
            cancel_admission(self.admission, user=self.director)

    def test_pending_fee_change_preserved_and_revalidated(self):
        self._pay("5000.00", key="rev-b8-1")
        req = create_fee_change_request(
            admission=self.admission,
            proposed_agreed_fee="12000.00",
            reason="Pending during reversal",
            user=self.counsellor,
        )
        p2 = self._pay("8000.00", key="rev-b8-2")
        # Pending request unchanged even though net paid rose above proposed.
        req.refresh_from_db()
        self.assertEqual(req.status, FeeChangeRequestStatus.PENDING)
        with self.assertRaises(Exception):
            approve_fee_change_request(request_obj=req, reviewer=self.admin)
        reverse_payment(payment=p2, user=self.director, reason="Extra payment error")
        req.refresh_from_db()
        self.assertEqual(req.status, FeeChangeRequestStatus.PENDING)
        self.assertEqual(req.proposed_agreed_fee, Decimal("12000.00"))
        # After reverse, net paid 5000 — approval of 12000 valid again.
        approve_fee_change_request(request_obj=req, reviewer=self.admin)
        self.admission.refresh_from_db()
        self.assertEqual(self.admission.agreed_fee, Decimal("12000.00"))

    def test_cross_date_reporting(self):
        pay = self._pay("5000.00", key="rev-cross")
        yesterday = timezone.localdate() - timedelta(days=1)
        Payment.objects.filter(pk=pay.pk).update(payment_date=yesterday)
        pay.refresh_from_db()
        reverse_payment(payment=pay, user=self.director, reason="Backdated correction")
        gross_y = todays_gross_recorded_collections(on_date=yesterday)
        adj_y = todays_reversal_adjustments(on_date=yesterday)
        adj_today = todays_reversal_adjustments()
        self.assertEqual(gross_y["total"], Decimal("5000.00"))
        self.assertEqual(adj_y["total"], Decimal("0.00"))
        self.assertEqual(adj_today["total"], Decimal("5000.00"))
        valid_today = todays_collection_summary()
        self.assertEqual(valid_today["total"], Decimal("0.00"))

    def test_batch_attribution_after_transfer(self):
        from apps.admissions.tests.test_admission_management import make_batch_for_course

        pay = self._pay("2000.00", key="rev-batch")
        original_batch_id = pay.batch_at_payment_id
        new_batch = make_batch_for_course(
            self.course,
            user=self.manager,
            mobile="9000999888",
            name="Transfer Faculty",
        )
        self.admission.batch = new_batch
        self.admission.save(update_fields=["batch", "updated_at"])
        reverse_payment(payment=pay, user=self.director, reason="Transfer-time reverse")
        pay.refresh_from_db()
        self.assertEqual(pay.batch_at_payment_id, original_batch_id)
        self.assertNotEqual(pay.batch_at_payment_id, new_batch.pk)
        net = todays_net_recorded_activity()
        self.assertEqual(net["adjustments"]["total"], Decimal("2000.00"))

    def test_negative_net_recorded_activity(self):
        pay = self._pay("1000.00", key="rev-neg")
        Payment.objects.filter(pk=pay.pk).update(
            payment_date=timezone.localdate() - timedelta(days=1)
        )
        reverse_payment(payment=pay, user=self.director, reason="Prior day reverse today")
        net = todays_net_recorded_activity()
        self.assertEqual(net["gross"]["total"], Decimal("0.00"))
        self.assertEqual(net["adjustments"]["total"], Decimal("1000.00"))
        self.assertEqual(net["total"], Decimal("-1000.00"))

    def test_csrf_protects_reverse(self):
        pay = self._pay("1000.00", key="rev-csrf")
        self.client.force_login(self.director)
        self.client.handler.enforce_csrf_checks = True
        response = self.client.post(
            reverse("reverse_payment", kwargs={"pk": pay.pk}),
            {
                "reversal_reason": "CSRF check",
                "confirm_erroneous_entry": "on",
            },
        )
        self.assertEqual(response.status_code, 403)

    def test_django_admin_readonly(self):
        ma = PaymentAdmin(Payment, site)
        self.director.is_staff = True
        self.director.save(update_fields=["is_staff"])
        request = type("R", (), {"user": self.director})()
        self.assertFalse(ma.has_add_permission(request))
        self.assertFalse(ma.has_delete_permission(request))
        self.assertIn("reversed_by", ma.readonly_fields)
        self.assertIn("reversal_reason", ma.readonly_fields)

    def test_atomic_rollback(self):
        pay = self._pay("1000.00", key="rev-rollback")
        with mock.patch(
            "apps.finance.models.Payment.save",
            side_effect=RuntimeError("boom"),
        ):
            with self.assertRaises(RuntimeError):
                reverse_payment(payment=pay, user=self.director, reason="Will fail")
        pay.refresh_from_db()
        self.assertEqual(pay.status, PaymentStatus.POSTED)
        self.assertIsNone(pay.reversed_at)

    def test_dashboard_includes_reporting_layers(self):
        pay = self._pay("1500.00", key="rev-dash")
        reverse_payment(payment=pay, user=self.director, reason="Dashboard check")
        context = build_dashboard_context(user=self.finance)
        self.assertIsNotNone(context["net_recorded"])
        self.assertEqual(context["finance_summary"]["total"], Decimal("0.00"))
        self.assertEqual(context["net_recorded"]["gross"]["total"], Decimal("1500.00"))
        self.assertEqual(context["net_recorded"]["adjustments"]["total"], Decimal("1500.00"))
        self.assertEqual(context["net_recorded"]["total"], Decimal("0.00"))

    def test_http_director_reverse_flow(self):
        pay = self._pay("1200.00", key="rev-http")
        self.client.force_login(self.director)
        get_resp = self.client.get(reverse("reverse_payment", kwargs={"pk": pay.pk}))
        self.assertEqual(get_resp.status_code, 200)
        self.assertContains(get_resp, pay.payment_number)
        post = self.client.post(
            reverse("reverse_payment", kwargs={"pk": pay.pk}),
            {
                "reversal_reason": "Entered twice by mistake",
                "confirm_erroneous_entry": "on",
            },
        )
        self.assertEqual(post.status_code, 302)
        pay.refresh_from_db()
        self.assertEqual(pay.status, PaymentStatus.REVERSED)

    def test_query_budget_still_bounded(self):
        self._pay("100.00", key="rev-q")
        with CaptureQueriesContext(connection) as captured:
            context = build_dashboard_context(user=self.finance)
        self.assertLessEqual(len(captured), context["dashboard_query_budget"] + 5)


class PaymentReversalMigrationTests(TestCase):
    def test_reversal_fields_and_constraint(self):
        names = {f.name for f in Payment._meta.get_fields()}
        self.assertIn("reversed_by", names)
        self.assertIn("reversed_at", names)
        self.assertIn("reversal_reason", names)
        constraint_names = {c.name for c in Payment._meta.constraints}
        self.assertIn("finance_payment_reversal_metadata_consistent", constraint_names)
