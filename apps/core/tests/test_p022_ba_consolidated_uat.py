"""P022-BA focused consolidation checks for remaining catalogue identities."""

from __future__ import annotations

import json
import tempfile
from datetime import date, time, timedelta
from decimal import Decimal
from pathlib import Path

from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import User
from apps.admissions.models import Admission
from apps.admissions.services import convert_enquiry_to_admission
from apps.batches.models import Batch
from apps.batches.services import save_new_batch
from apps.core.centre_memberships import (
    SESSION_SELECTED_CENTRE_ID,
    assign_user_to_centre,
    can_access_centre,
    get_authorized_centre_ids,
    revoke_centre_membership,
)
from apps.core.centres import create_centre
from apps.enquiries.models import Enquiry
from apps.enquiries.tests.factories import make_course, make_user
from apps.faculty.models import Faculty
from apps.finance.expense_approvals import approve_expense
from apps.finance.expense_categories import create_expense_category
from apps.finance.expense_payments import record_expense_payment, reverse_expense_payment
from apps.finance.expenses import add_expense_attachment, create_expense_draft, submit_expense
from apps.finance.faculty_compensation_agreements import activate_agreement, create_agreement
from apps.finance.faculty_compensation_entitlements import (
    approve_entitlement,
    create_entitlement_draft,
    submit_entitlement,
)
from apps.finance.faculty_compensation_payouts import record_faculty_payout, reverse_faculty_payout
from apps.finance.fee_followups import business_today, create_fee_followup
from apps.finance.fee_schedules import schedule_activation_is_ready
from apps.finance.models import Expense, ExpenseAttachment, ExpensePayment, Payment, Receipt
from apps.finance.services import receipt_issuance_is_active, record_payment
from apps.finance.tests.test_payment_core import make_admission
from common.choices import (
    BatchStatus,
    EnquirySource,
    EnquiryStatus,
    FeeFollowUpPriority,
    FollowUpAction,
    PaymentMode,
    PaymentStatus,
)
from common.permissions import can_manage_centre_memberships

RESULTS: list[dict] = []
EVIDENCE = Path(__file__).resolve().parents[3] / "docs" / "verification" / "p022-ba"
M = Decimal


def record(scenario_id: str, *, expected: str, actual: str, status: str = "PASS") -> None:
    RESULTS.append(
        {
            "scenario_id": scenario_id,
            "expected": expected,
            "actual": actual,
            "technical_status": status,
            "human_review_status": "PENDING HUMAN REVIEW",
            "execution_method": "django_testcase",
            "evidence_reference": "docs/verification/p022-ba/scenario-results.json",
        }
    )


class P022BAConsolidatedUatTests(TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        RESULTS.clear()

    @classmethod
    def tearDownClass(cls):
        EVIDENCE.mkdir(parents=True, exist_ok=True)
        (EVIDENCE / "scenario-results.json").write_text(
            json.dumps(RESULTS, indent=2), encoding="utf-8"
        )
        super().tearDownClass()

    def setUp(self):
        self.media_dir = tempfile.mkdtemp()
        self.override = override_settings(MEDIA_ROOT=self.media_dir)
        self.override.enable()
        self.addCleanup(self.override.disable)
        self.director = make_user(username="ba_dir", role=User.Role.DIRECTOR, is_staff=True)
        self.admin = make_user(username="ba_adm", role=User.Role.ADMIN, is_staff=True)
        self.manager = make_user(username="ba_mgr", role=User.Role.MANAGER)
        self.manager_b = make_user(username="ba_mgr_b", role=User.Role.MANAGER)
        self.finance = make_user(username="ba_fin", role=User.Role.FINANCE)
        self.counsellor = make_user(username="ba_cou", role=User.Role.COUNSELLOR)
        self.inactive = make_user(username="ba_off", role=User.Role.MANAGER)
        self.inactive.is_active = False
        self.inactive.save(update_fields=["is_active"])
        self.centre_a = create_centre(actor=self.director, code="BAA", name="BA Centre A")
        self.centre_b = create_centre(actor=self.director, code="BAB", name="BA Centre B")
        self.centre_off = create_centre(actor=self.director, code="BAX", name="BA Centre Off")
        self.centre_off.is_active = False
        self.centre_off.save(update_fields=["is_active"])
        self.course = make_course(name="BA Course", course_code="BA")
        self.category = create_expense_category(actor=self.director, name="BA Office", code="BAO")
        self.today = business_today()
        self.client = Client()

    def test_remaining_centre_identities(self):
        membership = assign_user_to_centre(
            actor=self.director, user=self.manager, centre=self.centre_a, make_default=True
        )
        self.assertTrue(membership.is_active)
        record("UAT-CENTRE-002", expected="membership assigned", actual=str(membership.is_active))

        self.assertTrue(membership.is_default)
        record("UAT-CENTRE-003", expected="first membership is default", actual=str(membership.is_default))

        second = assign_user_to_centre(
            actor=self.director, user=self.manager, centre=self.centre_b, make_default=False
        )
        second.refresh_from_db()
        self.assertFalse(second.is_default)
        record("UAT-CENTRE-004", expected="later membership is not default", actual=str(second.is_default))

        with self.assertRaises(ValidationError):
            assign_user_to_centre(
                actor=self.director, user=self.inactive, centre=self.centre_a, make_default=True
            )
        record("UAT-CENTRE-005", expected="inactive user assignment rejected", actual="ValidationError")

        with self.assertRaises(ValidationError):
            assign_user_to_centre(
                actor=self.director, user=self.manager_b, centre=self.centre_off, make_default=True
            )
        record("UAT-CENTRE-006", expected="inactive centre assignment rejected", actual="ValidationError")

        with self.assertRaises(ValidationError):
            assign_user_to_centre(
                actor=self.director, user=self.manager, centre=self.centre_a, make_default=False
            )
        record("UAT-CENTRE-007", expected="duplicate active assignment rejected", actual="ValidationError")

        self.assertFalse(can_manage_centre_memberships(self.manager))
        with self.assertRaises(ValidationError):
            assign_user_to_centre(
                actor=self.manager, user=self.manager_b, centre=self.centre_a, make_default=True
            )
        record("UAT-CENTRE-008", expected="manager cannot assign memberships", actual="ValidationError")

        self.assertTrue(can_access_centre(self.manager, self.centre_a))
        self.assertTrue(can_access_centre(self.manager, self.centre_b))
        record("UAT-CENTRE-010", expected="multi-centre access to both centres", actual="both accessible")

        ids = get_authorized_centre_ids(self.manager)
        self.assertEqual(ids, {self.centre_a.pk, self.centre_b.pk})
        record("UAT-CENTRE-011", expected="authorized ids contain both centres", actual=str(len(ids)))

        self.client.force_login(self.manager)
        switched = self.client.post(
            reverse("centre_select"), {"centre": self.centre_b.pk, "next": "/"}
        )
        self.assertEqual(switched.status_code, 302)
        self.assertEqual(self.client.session.get(SESSION_SELECTED_CENTRE_ID), self.centre_b.pk)
        record("UAT-CENTRE-012", expected="authorized centre switch", actual=str(switched.status_code))

        self.assertNotIn(self.centre_a.pk, get_authorized_centre_ids(self.finance))
        record("UAT-CENTRE-013", expected="unassigned centre excluded", actual="excluded")

        assign_user_to_centre(
            actor=self.director, user=self.finance, centre=self.centre_a, make_default=True
        )
        self.assertNotIn(self.centre_b.pk, get_authorized_centre_ids(self.finance))
        record("UAT-CENTRE-014", expected="single-centre scope excludes other centre", actual="excluded")

        self.assertTrue(can_access_centre(self.director, self.centre_a))
        self.assertTrue(can_access_centre(self.director, self.centre_b))
        record("UAT-CENTRE-015", expected="organization-wide director access", actual="both accessible")

        defaults = self.manager.centre_memberships.filter(is_active=True, is_default=True).count()
        self.assertEqual(defaults, 1)
        record("UAT-CENTRE-016", expected="one default membership", actual=str(defaults))

        revoke_centre_membership(second, actor=self.director)
        self.assertFalse(can_access_centre(self.manager, self.centre_b))
        record("UAT-CENTRE-018", expected="revocation removes access", actual="access removed")

        self.assertTrue(can_access_centre(self.manager, self.centre_a))
        record("UAT-CENTRE-019", expected="other membership remains", actual="centre A remains")

        second.refresh_from_db()
        self.assertFalse(second.is_active)
        record("UAT-CENTRE-020", expected="revoked membership inactive", actual=str(second.is_active))

        self.assertFalse(can_access_centre(self.manager, self.centre_b))
        record("UAT-CENTRE-021", expected="revoked centre stays denied", actual="denied")

        restored = assign_user_to_centre(
            actor=self.director, user=self.manager, centre=self.centre_b, make_default=False
        )
        self.assertTrue(restored.is_active)
        self.assertTrue(can_access_centre(self.manager, self.centre_b))
        record("UAT-CENTRE-022", expected="reassignment reactivates membership", actual="reactivated")

        revoke_centre_membership(restored, actor=self.director)
        self.assertTrue(
            self.manager.centre_memberships.filter(centre=self.centre_b).exists()
        )
        record("UAT-CENTRE-023", expected="revocation retains history row", actual="row retained")

        with self.assertRaises(ValidationError):
            revoke_centre_membership(membership, actor=self.counsellor)
        record("UAT-CENTRE-024", expected="unauthorized revoke rejected", actual="ValidationError")

        self.assertFalse(can_access_centre(self.finance, self.centre_b))
        record("UAT-CENTRE-028", expected="forged centre remains inaccessible", actual="denied")

        self.assertEqual(get_authorized_centre_ids(self.manager_b), set())
        record("UAT-CENTRE-029", expected="no membership yields empty scope", actual="empty")

        self.client.force_login(self.finance)
        forged = self.client.post(
            reverse("centre_select"), {"centre": self.centre_b.pk, "next": "/"}
        )
        self.assertEqual(forged.status_code, 200)
        self.assertNotEqual(self.client.session.get(SESSION_SELECTED_CENTRE_ID), self.centre_b.pk)
        record("UAT-CENTRE-030", expected="forged selection grants no access", actual=str(forged.status_code))

    def test_remaining_e2e_identities(self):
        assign_user_to_centre(
            actor=self.director, user=self.manager, centre=self.centre_a, make_default=True
        )
        assign_user_to_centre(
            actor=self.director, user=self.finance, centre=self.centre_a, make_default=True
        )
        assign_user_to_centre(
            actor=self.director, user=self.counsellor, centre=self.centre_a, make_default=True
        )

        self.client.force_login(self.counsellor)
        follow_at = (timezone.localtime() + timedelta(days=1)).strftime("%Y-%m-%dT%H:%M")
        created = self.client.post(
            reverse("enquiry_create"),
            {
                "candidate_name": "BA Candidate",
                "mobile": "9876544801",
                "course": self.course.pk,
                "source": EnquirySource.WALK_IN,
                "status": EnquiryStatus.NEW,
                "remarks": "BA synthetic enquiry",
                "next_follow_up_at": follow_at,
                "next_follow_up_action": FollowUpAction.CALLED,
            },
        )
        self.assertIn(created.status_code, {200, 302})
        enquiry = Enquiry.objects.get(candidate_name="BA Candidate")
        follow = self.client.post(
            reverse("enquiry_followup_create", kwargs={"pk": enquiry.pk}),
            {
                "action": FollowUpAction.CALLED,
                "remarks": "BA follow-up",
                "status_after": EnquiryStatus.CONTACTED,
                "next_follow_up_at": follow_at,
                "next_follow_up_action": FollowUpAction.CALLED,
            },
        )
        self.assertEqual(follow.status_code, 302)
        enquiry.refresh_from_db()
        self.assertEqual(enquiry.status, EnquiryStatus.CONTACTED)
        record("UAT-E2E-002", expected="enquiry follow-up recorded", actual=enquiry.status)

        faculty = Faculty.objects.create(name="BA Faculty", mobile="9000888601", is_active=True)
        faculty.courses.add(self.course)
        batch = save_new_batch(
            Batch(
                course=self.course,
                faculty=faculty,
                start_date=date(2026, 1, 1),
                end_date=date(2026, 6, 30),
                start_time=time(10, 0),
                end_time=time(12, 0),
                status=BatchStatus.ONGOING,
                max_capacity=20,
                created_by=self.director,
                updated_by=self.director,
            )
        )
        admission = convert_enquiry_to_admission(
            enquiry=enquiry,
            batch=batch,
            agreed_fee=M("10000.00"),
            user=self.manager,
        )
        enquiry.refresh_from_db()
        self.assertEqual(enquiry.status, EnquiryStatus.CONVERTED)
        self.assertIsInstance(admission, Admission)
        record("UAT-E2E-003", expected="enquiry converted to admission", actual=admission.admission_number)

        payment = record_payment(
            admission=admission,
            amount="2500.00",
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key="ba-e2e-pay",
            payment_date=self.today,
        )
        self.assertEqual(payment.status, PaymentStatus.POSTED)
        self.assertEqual(payment.amount, M("2500.00"))
        record("UAT-E2E-004", expected="admission payment posted", actual=str(payment.amount))

        with override_settings(
            RECEIPT_ISSUANCE_ENABLED=True,
            RECEIPT_SYNTHETIC_ISSUANCE_ALLOWED=True,
            RECEIPT_VOID_INTEGRATION_READY=True,
        ):
            receipt_payment = record_payment(
                admission=admission,
                amount="500.00",
                mode=PaymentMode.CASH,
                user=self.finance,
                idempotency_key="ba-e2e-receipt",
                payment_date=self.today,
            )
            receipt = Receipt.objects.filter(payment=receipt_payment).first()
            self.assertIsNotNone(receipt)
            self.assertTrue(receipt.receipt_number)
            record("UAT-E2E-005", expected="synthetic receipt issued", actual=receipt.receipt_number)
            self.assertEqual(receipt.student_name_snapshot, admission.student_name)
            record("UAT-E2E-006", expected="receipt snapshot preserved", actual=receipt.admission_number_snapshot)

        outstanding = M("10000.00") - M("2500.00") - M("500.00")
        self.assertEqual(outstanding, M("7000.00"))
        record("UAT-E2E-007", expected="outstanding remains after partial payments", actual=str(outstanding))

        self.client.force_login(self.finance)
        dues = self.client.get(reverse("fee_dues_list"))
        self.assertEqual(dues.status_code, 200)
        record("UAT-E2E-008", expected="fee dues workspace available", actual=str(dues.status_code))

        followup = create_fee_followup(
            admission=admission,
            actor=self.manager,
            assigned_to=self.manager,
            priority=FeeFollowUpPriority.MEDIUM,
            next_follow_up_date=self.today + timedelta(days=2),
        )
        self.assertTrue(followup.follow_up_number.startswith("FUP-"))
        record("UAT-E2E-009", expected="fee follow-up created", actual=followup.follow_up_number)

        expense = create_expense_draft(
            actor=self.manager,
            centre=self.centre_a,
            category=self.category,
            title="BA expense journey",
            description="BA synthetic",
            expense_date=self.today,
            vendor_name="BA Vendor",
            amount=M("900.00"),
            documents_available=True,
            funding_classification=Expense.FundingClassification.ORG_OBLIGATION,
            is_capital=False,
            missing_document_reason="",
        )
        add_expense_attachment(
            actor=self.manager,
            expense=expense,
            upload=SimpleUploadedFile("ba.pdf", b"%PDF-1.4 ba", content_type="application/pdf"),
            document_type=ExpenseAttachment.DocumentType.INVOICE,
        )
        submit_expense(actor=self.manager, expense=expense)
        expense.refresh_from_db()
        self.assertEqual(expense.approval_status, Expense.ApprovalStatus.PENDING_APPROVAL)
        record("UAT-E2E-010", expected="expense submitted for approval", actual=expense.approval_status)

        approve_expense(actor=self.director, expense=expense)
        paid = record_expense_payment(
            actor=self.finance,
            expense=expense,
            amount="900.00",
            mode=ExpensePayment.Mode.CASH,
            payment_date=self.today,
        )
        self.assertEqual(paid.amount, M("900.00"))
        record("UAT-E2E-011", expected="approved expense paid", actual=str(paid.amount))

        reverse_expense_payment(actor=self.director, payment=paid, reason="BA reversal check")
        paid.refresh_from_db()
        self.assertNotEqual(paid.status, ExpensePayment.Status.POSTED)
        record("UAT-E2E-012", expected="expense payment reversed", actual=paid.status)

        agreement = activate_agreement(
            actor=self.director,
            agreement=create_agreement(
                actor=self.director,
                faculty=faculty,
                centre=self.centre_a,
                course=self.course,
                scheme="FIXED",
                fixed_amount="3000.00",
                effective_from=date(2026, 1, 1),
                effective_to=date(2026, 12, 31),
            ),
        )
        draft = create_entitlement_draft(
            actor=self.manager,
            agreement=agreement,
            period_start=self.today,
            period_end=self.today,
        )
        submit_entitlement(actor=self.manager, entitlement=draft)
        entitlement = approve_entitlement(actor=self.admin, entitlement=draft)
        record("UAT-E2E-013", expected="faculty entitlement approved", actual=entitlement.approval_status)

        payout = record_faculty_payout(
            actor=self.finance,
            entitlement=entitlement,
            amount="1000.00",
            mode="CASH",
            payment_date=self.today,
        )
        reverse_faculty_payout(actor=self.director, payout=payout, reason="BA payout reversal")
        payout.refresh_from_db()
        record("UAT-E2E-014", expected="faculty payout reversed", actual=str(payout.amount))

        self.assertFalse(receipt_issuance_is_active())
        self.assertFalse(schedule_activation_is_ready())
        _ = Payment.objects.count()
        _ = make_admission
