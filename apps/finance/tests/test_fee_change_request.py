"""P015-B3 / B8 fee-change request and approval workflow tests."""

from decimal import Decimal
from unittest import mock

from django.contrib.admin.sites import site
from django.db import connection, transaction
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import User
from apps.admissions.models import Admission
from apps.enquiries.tests.factories import make_course, make_user
from apps.finance.admin import FeeChangeRequestAdmin
from apps.finance.models import FeeChangeRequest, Payment
from apps.finance.services import (
    admission_financial_summary,
    approve_fee_change_request,
    create_fee_change_request,
    net_paid,
    outstanding_balance,
    payment_status_for,
    record_payment,
    reject_fee_change_request,
    todays_collection_summary,
)
from apps.finance.tests.test_payment_core import make_admission
from common.choices import (
    AdmissionPaymentStatus,
    AdmissionStatus,
    FeeChangeRequestStatus,
    PaymentMode,
)


class FeeChangeRequestWorkflowTests(TestCase):
    def setUp(self):
        self.counsellor = make_user(username="fc_counsellor", role=User.Role.COUNSELLOR)
        self.admin = make_user(username="fc_admin", role=User.Role.ADMIN)
        self.director = make_user(username="fc_director", role=User.Role.DIRECTOR)
        self.manager = make_user(username="fc_manager", role=User.Role.MANAGER)
        self.finance = make_user(username="fc_finance", role=User.Role.FINANCE)
        self.course = make_course(name="Fee Change Course", course_code="FCC")
        self.admission = make_admission(
            course=self.course,
            agreed_fee="15000.00",
            user=self.manager,
            student_name="Fee Change Student",
            mobile="9876501111",
        )
        record_payment(
            admission=self.admission,
            amount="5000.00",
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key="fc-seed-pay",
        )
        self.admission.refresh_from_db()

    def _create_pending(self, *, proposed="12000.00", user=None):
        return create_fee_change_request(
            admission=self.admission,
            proposed_agreed_fee=proposed,
            reason="Scholarship adjustment after first payment.",
            user=user or self.counsellor,
        )

    def test_authorized_request_creation(self):
        req = self._create_pending()
        self.assertEqual(req.status, FeeChangeRequestStatus.PENDING)
        self.assertEqual(req.original_agreed_fee, Decimal("15000.00"))
        self.assertEqual(req.proposed_agreed_fee, Decimal("12000.00"))
        self.admission.refresh_from_db()
        self.assertEqual(self.admission.agreed_fee, Decimal("15000.00"))

    def test_unauthorized_request_rejected(self):
        self.client.force_login(self.manager)
        response = self.client.post(
            reverse("fee_change_request_create", kwargs={"admission_pk": self.admission.pk}),
            {"proposed_agreed_fee": "12000.00", "reason": "Not allowed"},
        )
        self.assertEqual(response.status_code, 403)
        self.assertFalse(FeeChangeRequest.objects.exists())

    def test_missing_reason_rejected(self):
        with self.assertRaises(Exception):
            create_fee_change_request(
                admission=self.admission,
                proposed_agreed_fee="12000.00",
                reason="   ",
                user=self.counsellor,
            )

    def test_unchanged_fee_rejected(self):
        with self.assertRaises(Exception):
            create_fee_change_request(
                admission=self.admission,
                proposed_agreed_fee="15000.00",
                reason="Same fee",
                user=self.counsellor,
            )

    def test_negative_fee_rejected(self):
        with self.assertRaises(Exception):
            create_fee_change_request(
                admission=self.admission,
                proposed_agreed_fee="-1.00",
                reason="Invalid",
                user=self.counsellor,
            )

    def test_proposed_below_collected_rejected(self):
        with self.assertRaises(Exception):
            create_fee_change_request(
                admission=self.admission,
                proposed_agreed_fee="4000.00",
                reason="Too low",
                user=self.counsellor,
            )

    def test_duplicate_pending_blocked(self):
        self._create_pending()
        with self.assertRaises(Exception):
            self._create_pending(proposed="11000.00")

    def test_cancelled_admission_request_rejected(self):
        other = make_admission(
            course=make_course(name="Cancel Course", course_code="CX"),
            agreed_fee="8000.00",
            user=self.manager,
            mobile="9876502222",
        )
        other.status = AdmissionStatus.CANCELLED
        other.save(update_fields=["status"])
        with self.assertRaises(Exception):
            create_fee_change_request(
                admission=other,
                proposed_agreed_fee="7000.00",
                reason="Cancelled",
                user=self.counsellor,
            )

    def test_pending_does_not_modify_agreed_fee(self):
        self._create_pending()
        self.admission.refresh_from_db()
        self.assertEqual(self.admission.agreed_fee, Decimal("15000.00"))
        self.assertEqual(outstanding_balance(self.admission), Decimal("10000.00"))

    def test_admin_approval_scenario_a(self):
        req = self._create_pending(proposed="12000.00")
        approve_fee_change_request(request_obj=req, reviewer=self.admin, review_remarks="OK")
        self.admission.refresh_from_db()
        self.assertEqual(self.admission.agreed_fee, Decimal("12000.00"))
        self.assertEqual(net_paid(self.admission), Decimal("5000.00"))
        self.assertEqual(outstanding_balance(self.admission), Decimal("7000.00"))
        self.assertEqual(
            payment_status_for(self.admission),
            AdmissionPaymentStatus.PARTIALLY_PAID,
        )

    def test_director_approval(self):
        req = self._create_pending(proposed="13000.00")
        approve_fee_change_request(request_obj=req, reviewer=self.director)
        req.refresh_from_db()
        self.assertEqual(req.status, FeeChangeRequestStatus.APPROVED)
        self.admission.refresh_from_db()
        self.assertEqual(self.admission.agreed_fee, Decimal("13000.00"))

    def test_unauthorized_approval_rejected(self):
        req = self._create_pending()
        self.client.force_login(self.finance)
        response = self.client.post(
            reverse("fee_change_request_approve", kwargs={"pk": req.pk}),
            {"review_remarks": "No"},
        )
        self.assertEqual(response.status_code, 403)
        req.refresh_from_db()
        self.assertEqual(req.status, FeeChangeRequestStatus.PENDING)

    def test_manager_cannot_approve(self):
        req = self._create_pending()
        with self.assertRaises(Exception):
            approve_fee_change_request(request_obj=req, reviewer=self.manager)

    def test_self_approval_rejected(self):
        # Counsellor cannot approve; simulate admin who also requested.
        admin_req = create_fee_change_request(
            admission=self.admission,
            proposed_agreed_fee="12000.00",
            reason="Would need counsellor; force via service permission check.",
            user=self.counsellor,
        )
        admin_req.requested_by = self.admin
        admin_req.save(update_fields=["requested_by"])
        with self.assertRaises(Exception):
            approve_fee_change_request(request_obj=admin_req, reviewer=self.admin)

    def test_rejection_leaves_fee_unchanged(self):
        req = self._create_pending()
        reject_fee_change_request(
            request_obj=req,
            reviewer=self.admin,
            review_remarks="Insufficient justification.",
        )
        req.refresh_from_db()
        self.assertEqual(req.status, FeeChangeRequestStatus.REJECTED)
        self.admission.refresh_from_db()
        self.assertEqual(self.admission.agreed_fee, Decimal("15000.00"))

    def test_mandatory_rejection_reason(self):
        req = self._create_pending()
        with self.assertRaises(Exception):
            reject_fee_change_request(
                request_obj=req,
                reviewer=self.admin,
                review_remarks="  ",
            )

    def test_duplicate_approval_prevented(self):
        req = self._create_pending()
        approve_fee_change_request(request_obj=req, reviewer=self.admin)
        with self.assertRaises(Exception):
            approve_fee_change_request(request_obj=req, reviewer=self.director)

    def test_terminal_request_immutable(self):
        req = self._create_pending()
        reject_fee_change_request(
            request_obj=req,
            reviewer=self.admin,
            review_remarks="No",
        )
        req.refresh_from_db()
        req.proposed_agreed_fee = Decimal("9999.00")
        req.reason = "tamper"
        req.status = FeeChangeRequestStatus.APPROVED
        req.save()
        req.refresh_from_db()
        self.assertEqual(req.status, FeeChangeRequestStatus.REJECTED)
        self.assertEqual(req.proposed_agreed_fee, Decimal("12000.00"))
        self.assertEqual(req.reason, "Scholarship adjustment after first payment.")

    def test_stale_original_fee_blocks_approval(self):
        req = self._create_pending()
        # Simulate another authorized path changing fee (service apply).
        from apps.finance.services import apply_agreed_fee_from_approval

        apply_agreed_fee_from_approval(
            admission=self.admission,
            new_fee=Decimal("14000.00"),
            user=self.admin,
        )
        with self.assertRaises(Exception):
            approve_fee_change_request(request_obj=req, reviewer=self.admin)

    def test_additional_payment_invalidates_pending(self):
        req = self._create_pending(proposed="12000.00")
        record_payment(
            admission=self.admission,
            amount="8000.00",
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key="fc-extra-pay",
        )
        # Scenario D: collected 13000 > proposed 12000
        with self.assertRaises(Exception):
            approve_fee_change_request(request_obj=req, reviewer=self.admin)
        reject_fee_change_request(
            request_obj=req,
            reviewer=self.admin,
            review_remarks="Stale after additional payment.",
        )
        req.refresh_from_db()
        self.assertEqual(req.status, FeeChangeRequestStatus.REJECTED)
        self.assertEqual(req.proposed_agreed_fee, Decimal("12000.00"))

    def test_fully_paid_after_fee_reduction(self):
        req = self._create_pending(proposed="5000.00")
        approve_fee_change_request(request_obj=req, reviewer=self.admin)
        self.admission.refresh_from_db()
        self.assertEqual(outstanding_balance(self.admission), Decimal("0.00"))
        self.assertEqual(
            payment_status_for(self.admission),
            AdmissionPaymentStatus.FULLY_PAID,
        )

    def test_fee_increase_through_approval(self):
        req = self._create_pending(proposed="18000.00")
        approve_fee_change_request(request_obj=req, reviewer=self.admin)
        self.admission.refresh_from_db()
        self.assertEqual(self.admission.agreed_fee, Decimal("18000.00"))
        self.assertEqual(outstanding_balance(self.admission), Decimal("13000.00"))

    def test_atomic_rollback_on_approval_failure(self):
        req = self._create_pending()
        with mock.patch(
            "apps.finance.services.apply_agreed_fee_from_approval",
            side_effect=RuntimeError("boom"),
        ):
            with self.assertRaises(RuntimeError):
                approve_fee_change_request(request_obj=req, reviewer=self.admin)
        req.refresh_from_db()
        self.admission.refresh_from_db()
        self.assertEqual(req.status, FeeChangeRequestStatus.PENDING)
        self.assertEqual(self.admission.agreed_fee, Decimal("15000.00"))

    def test_payments_and_batch_attribution_unchanged(self):
        payment = Payment.objects.get(admission=self.admission)
        batch_id = payment.batch_at_payment_id
        amount = payment.amount
        number = payment.payment_number
        req = self._create_pending(proposed="12000.00")
        approve_fee_change_request(request_obj=req, reviewer=self.admin)
        payment.refresh_from_db()
        self.assertEqual(payment.amount, amount)
        self.assertEqual(payment.payment_number, number)
        self.assertEqual(payment.batch_at_payment_id, batch_id)

    def test_dashboard_collections_unchanged_by_approval(self):
        before = todays_collection_summary()
        req = self._create_pending(proposed="12000.00")
        approve_fee_change_request(request_obj=req, reviewer=self.admin)
        after = todays_collection_summary()
        self.assertEqual(before["total"], after["total"])
        self.assertEqual(before["cash"], after["cash"])
        self.assertEqual(before["payment_count"], after["payment_count"])

    def test_direct_fee_edit_still_blocked(self):
        self.client.force_login(self.manager)
        response = self.client.post(
            reverse("admission_update", kwargs={"pk": self.admission.pk}),
            {
                "student_name": self.admission.student_name,
                "mobile": self.admission.mobile,
                "batch": self.admission.batch_id,
                "admission_date": self.admission.admission_date.isoformat(),
                "agreed_fee": "9000.00",
                "remarks": "",
            },
        )
        self.assertEqual(response.status_code, 302)
        self.admission.refresh_from_db()
        self.assertEqual(self.admission.agreed_fee, Decimal("15000.00"))

    def test_django_admin_fee_change_readonly(self):
        ma = FeeChangeRequestAdmin(FeeChangeRequest, site)
        self.admin.is_staff = True
        self.admin.save(update_fields=["is_staff"])
        request = type("R", (), {"user": self.admin})()
        self.assertFalse(ma.has_add_permission(request))
        self.assertFalse(ma.has_delete_permission(request))
        # P021-B4: change POSTs denied; view remains via has_view_permission + readonly fields.
        self.assertFalse(ma.has_change_permission(request))
        self.assertEqual(
            set(ma.get_readonly_fields(request)),
            {
                "admission",
                "original_agreed_fee",
                "proposed_agreed_fee",
                "reason",
                "status",
                "requested_by",
                "requested_at",
                "reviewed_by",
                "reviewed_at",
                "review_remarks",
            },
        )

    def test_csrf_protects_approve_reject(self):
        req = self._create_pending()
        self.client.force_login(self.admin)
        csrf_client = self.client
        csrf_client.handler.enforce_csrf_checks = True
        approve_url = reverse("fee_change_request_approve", kwargs={"pk": req.pk})
        reject_url = reverse("fee_change_request_reject", kwargs={"pk": req.pk})
        self.assertEqual(csrf_client.post(approve_url, {"review_remarks": "x"}).status_code, 403)
        self.assertEqual(
            csrf_client.post(reject_url, {"review_remarks": "No"}).status_code,
            403,
        )

    def test_audit_history_preserved(self):
        req = self._create_pending(proposed="12000.00")
        approve_fee_change_request(
            request_obj=req,
            reviewer=self.director,
            review_remarks="Approved after review.",
        )
        req.refresh_from_db()
        self.assertEqual(req.original_agreed_fee, Decimal("15000.00"))
        self.assertEqual(req.proposed_agreed_fee, Decimal("12000.00"))
        self.assertEqual(req.requested_by_id, self.counsellor.pk)
        self.assertEqual(req.reviewed_by_id, self.director.pk)
        self.assertTrue(req.reviewed_at)
        self.assertIn("Approved", req.review_remarks)
        self.assertEqual(FeeChangeRequest.objects.filter(pk=req.pk).count(), 1)

    def test_http_create_and_list(self):
        self.client.force_login(self.counsellor)
        response = self.client.post(
            reverse("fee_change_request_create", kwargs={"admission_pk": self.admission.pk}),
            {
                "proposed_agreed_fee": "12000.00",
                "reason": "HTTP request path",
            },
        )
        self.assertEqual(response.status_code, 302)
        req = FeeChangeRequest.objects.get()
        list_resp = self.client.get(reverse("fee_change_request_list"))
        self.assertEqual(list_resp.status_code, 200)
        self.assertContains(list_resp, self.admission.admission_number)
        detail = self.client.get(reverse("fee_change_request_detail", kwargs={"pk": req.pk}))
        self.assertEqual(detail.status_code, 200)

    def test_new_request_after_terminal(self):
        req = self._create_pending(proposed="12000.00")
        reject_fee_change_request(
            request_obj=req,
            reviewer=self.admin,
            review_remarks="Try again later",
        )
        second = self._create_pending(proposed="11000.00")
        self.assertEqual(second.status, FeeChangeRequestStatus.PENDING)

    def test_pre_payment_edit_still_allowed_without_request(self):
        fresh = make_admission(
            course=make_course(name="Prepay Course", course_code="PP"),
            agreed_fee="10000.00",
            user=self.manager,
            mobile="9876503333",
        )
        self.client.force_login(self.manager)
        response = self.client.post(
            reverse("admission_update", kwargs={"pk": fresh.pk}),
            {
                "student_name": fresh.student_name,
                "mobile": fresh.mobile,
                "batch": fresh.batch_id,
                "admission_date": fresh.admission_date.isoformat(),
                "agreed_fee": "9500.00",
                "remarks": "",
            },
        )
        self.assertEqual(response.status_code, 302)
        fresh.refresh_from_db()
        self.assertEqual(fresh.agreed_fee, Decimal("9500.00"))
        self.assertFalse(FeeChangeRequest.objects.filter(admission=fresh).exists())

    def test_query_efficiency_list(self):
        from django.db import connection as db_connection
        from django.test.utils import CaptureQueriesContext

        for i in range(3):
            adm = make_admission(
                course=make_course(name=f"Q Course {i}", course_code=f"Q{i}"),
                agreed_fee="10000.00",
                user=self.manager,
                mobile=f"98765044{i}{i}",
            )
            record_payment(
                admission=adm,
                amount="1000.00",
                mode=PaymentMode.CASH,
                user=self.admin,
                idempotency_key=f"fc-q-{i}",
            )
            create_fee_change_request(
                admission=adm,
                proposed_agreed_fee="9000.00",
                reason="Query check",
                user=self.counsellor,
            )
        self.client.force_login(self.admin)
        with CaptureQueriesContext(db_connection) as ctx:
            response = self.client.get(reverse("fee_change_request_list"))
            self.assertEqual(response.status_code, 200)
        self.assertLessEqual(len(ctx), 30)


class FeeChangeMigrationTests(TestCase):
    def test_fee_change_table_exists(self):
        table_names = connection.introspection.table_names()
        self.assertIn(FeeChangeRequest._meta.db_table, table_names)

    def test_partial_unique_constraint_present(self):
        constraint_names = {
            c.name for c in FeeChangeRequest._meta.constraints
        }
        self.assertIn("finance_feechange_one_pending_per_admission", constraint_names)
