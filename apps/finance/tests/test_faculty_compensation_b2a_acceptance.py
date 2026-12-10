"""P019-B2A consolidated acceptance for faculty compensation entitlements."""

from datetime import date, time
from decimal import Decimal
from pathlib import Path

from django.core.exceptions import ValidationError
from django.test import Client, TestCase
from django.urls import reverse

from apps.accounts.models import User
from apps.admissions.models import Admission
from apps.admissions.services import save_new_admission
from apps.batches.models import Batch
from apps.batches.services import save_new_batch
from apps.core.centre_memberships import assign_user_to_centre
from apps.core.centres import create_centre
from apps.courses.models import Course
from apps.enquiries.tests.factories import make_user
from apps.faculty.models import Faculty
from apps.finance import models as finance_models
from apps.finance.faculty_compensation_agreements import (
    activate_agreement,
    create_agreement,
)
from apps.finance.faculty_compensation_entitlements import (
    create_entitlement_draft,
    revise_entitlement_draft,
    submit_entitlement,
    withdraw_entitlement,
)
from apps.finance.models import (
    Expense,
    ExpensePayment,
    FacultyCompensationApprovalHistory,
    FacultyCompensationEntitlement,
    Payment,
)
from apps.finance.tests._faculty_compensation_b2a_scenario_defs import build_scenarios
from common.choices import AdmissionStatus, BatchStatus, PaymentMode, PaymentStatus
from common.permissions import can_draft_faculty_compensation_entitlements


class _Ctx:
    def __init__(self, test: "FacultyCompensationB2AAcceptanceTests"):
        self.test = test
        self.director = test.director
        self.admin = test.admin
        self.manager = test.manager
        self.accountant = test.accountant
        self.counsellor = test.counsellor
        self.faculty = test.faculty
        self.fixed_agreement = test.fixed_agreement
        self.percent_agreement = test.percent_agreement
        self.inactive_agreement = test.inactive_agreement
        self.fixed_draft = test.fixed_draft
        self.fixed_pending = test.fixed_pending
        self.percent_draft = test.percent_draft
        self.other_centre_entitlement = test.other_centre_entitlement
        self.withdrawn = test.withdrawn
        self.withdrawn_number = test.withdrawn_number
        self.resubmitted = test.resubmitted
        self.baseline_expense = test.baseline_expense
        self.baseline_payment = test.baseline_payment
        self.baseline_epayment = test.baseline_epayment

    def fm(self):
        return finance_models

    def assert_true(self, value):
        self.test.assertTrue(value)

    def assert_false(self, value):
        self.test.assertFalse(value)

    def assert_eq(self, a, b):
        self.test.assertEqual(a, b)

    def assert_raises_validation(self, fn):
        with self.test.assertRaises(ValidationError):
            fn()

    def client_as(self, user):
        client = Client()
        client.force_login(user)
        return client

    def list_status(self, user):
        return self.client_as(user).get(reverse("faculty_compensation_entitlement_list")).status_code

    def create_status(self, user):
        return self.client_as(user).get(reverse("faculty_compensation_entitlement_create")).status_code

    def detail_status(self, user, row):
        return self.client_as(user).get(
            reverse("faculty_compensation_entitlement_detail", args=[row.pk])
        ).status_code

    def filter_status(self, status):
        return self.client_as(self.director).get(
            reverse("faculty_compensation_entitlement_list"), {"status": status}
        ).status_code

    def filter_scheme(self, scheme):
        return self.client_as(self.director).get(
            reverse("faculty_compensation_entitlement_list"), {"scheme": scheme}
        ).status_code

    def search_q(self, q):
        return self.client_as(self.director).get(
            reverse("faculty_compensation_entitlement_list"), {"q": q}
        ).status_code

    def list_contains(self, user, text):
        resp = self.client_as(user).get(reverse("faculty_compensation_entitlement_list"))
        return text.lower() in resp.content.decode("utf-8").lower()

    def configs_link_entitlements(self):
        resp = self.client_as(self.director).get(reverse("faculty_compensation_agreement_list"))
        return "faculty-compensation/entitlements" in resp.content.decode("utf-8")

    def can_draft(self, user):
        return can_draft_faculty_compensation_entitlements(user)

    def has_event(self, row, event_type):
        return FacultyCompensationApprovalHistory.objects.filter(
            entitlement=row, event_type=event_type
        ).exists()

    def try_inactive_agreement(self):
        return create_entitlement_draft(
            actor=self.director,
            agreement=self.inactive_agreement,
            period_start=date(2026, 3, 1),
            period_end=date(2026, 3, 31),
        )

    def try_empty_percent_period(self):
        return create_entitlement_draft(
            actor=self.director,
            agreement=self.percent_agreement,
            period_start=date(2026, 8, 1),
            period_end=date(2026, 8, 31),
        )

    def try_inverted_period(self):
        return create_entitlement_draft(
            actor=self.director,
            agreement=self.fixed_agreement,
            period_start=date(2026, 4, 30),
            period_end=date(2026, 4, 1),
        )

    def try_counsellor_draft(self):
        return create_entitlement_draft(
            actor=self.counsellor,
            agreement=self.fixed_agreement,
            period_start=date(2026, 5, 1),
            period_end=date(2026, 5, 31),
        )

    def try_revise_pending(self):
        return revise_entitlement_draft(
            actor=self.director,
            entitlement=self.fixed_pending,
            period_start=date(2026, 2, 1),
            period_end=date(2026, 2, 28),
        )

    def try_withdraw_no_reason(self):
        return withdraw_entitlement(
            actor=self.director, entitlement=self.fixed_pending, reason=""
        )

    def try_withdraw_draft(self):
        return withdraw_entitlement(
            actor=self.director, entitlement=self.fixed_draft, reason="nope"
        )

    def try_period_before_agreement(self):
        return create_entitlement_draft(
            actor=self.director,
            agreement=self.fixed_agreement,
            period_start=date(2025, 1, 1),
            period_end=date(2025, 1, 31),
        )

    def check_idempotent(self):
        a = create_entitlement_draft(
            actor=self.director,
            agreement=self.fixed_agreement,
            period_start=date(2026, 10, 1),
            period_end=date(2026, 10, 31),
            idempotency_key="b2a-idem",
        )
        b = create_entitlement_draft(
            actor=self.director,
            agreement=self.fixed_agreement,
            period_start=date(2026, 11, 1),
            period_end=date(2026, 11, 30),
            idempotency_key="b2a-idem",
        )
        return a.pk == b.pk

    def resubmit_pending(self):
        return submit_entitlement(actor=self.director, entitlement=self.fixed_pending)


class FacultyCompensationB2AAcceptanceTests(TestCase):
    def setUp(self):
        self.director = make_user(username="fce_b2a_dir", role=User.Role.DIRECTOR)
        self.admin = make_user(username="fce_b2a_admin", role=User.Role.ADMIN)
        self.manager = make_user(username="fce_b2a_mgr", role=User.Role.MANAGER)
        self.accountant = make_user(username="fce_b2a_fin", role=User.Role.FINANCE)
        self.counsellor = make_user(username="fce_b2a_cou", role=User.Role.COUNSELLOR)
        self.centre_a = create_centre(actor=self.director, code="B2A", name="B2A Centre A")
        self.centre_b = create_centre(actor=self.director, code="B2B", name="B2A Centre B")
        assign_user_to_centre(
            actor=self.director, user=self.manager, centre=self.centre_a, make_default=True
        )
        assign_user_to_centre(
            actor=self.director, user=self.accountant, centre=self.centre_a, make_default=True
        )
        self.course_se, _ = Course.objects.get_or_create(
            name="Spoken English", defaults={"course_code": "SE", "is_active": True}
        )
        self.course_py, _ = Course.objects.get_or_create(
            name="Python", defaults={"course_code": "PY", "is_active": True}
        )
        for course, code in ((self.course_se, "SE"), (self.course_py, "PY")):
            if not course.course_code:
                course.course_code = code
                course.save(update_fields=["course_code"])
        self.faculty = Faculty.objects.create(
            name="B2A Trainer", mobile="9000444001", is_active=True
        )
        self.faculty.courses.add(self.course_se, self.course_py)

        self.baseline_expense = Expense.objects.count()
        self.baseline_payment = Payment.objects.count()
        self.baseline_epayment = ExpensePayment.objects.count()

        self.fixed_agreement = create_agreement(
            actor=self.director,
            faculty=self.faculty,
            centre=self.centre_a,
            course=self.course_se,
            scheme="FIXED",
            fixed_amount="10000",
            effective_from=date(2026, 1, 1),
            effective_to=date(2026, 12, 31),
        )
        self.fixed_agreement = activate_agreement(
            actor=self.director, agreement=self.fixed_agreement
        )
        self.percent_agreement = create_agreement(
            actor=self.director,
            faculty=self.faculty,
            centre=self.centre_a,
            course=self.course_py,
            scheme="PERCENT_COLLECTIONS",
            percent_rate="40",
            effective_from=date(2026, 1, 1),
        )
        self.percent_agreement = activate_agreement(
            actor=self.director, agreement=self.percent_agreement
        )
        self.inactive_agreement = create_agreement(
            actor=self.director,
            faculty=self.faculty,
            centre=self.centre_a,
            course=self.course_se,
            scheme="FIXED",
            fixed_amount="2000",
            effective_from=date(2027, 1, 1),
        )

        batch = save_new_batch(
            Batch(
                course=self.course_py,
                faculty=self.faculty,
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
        admission = save_new_admission(
            Admission(
                student_name="B2A Student",
                mobile="9876544011",
                course=self.course_py,
                batch=batch,
                admission_date=date(2026, 3, 1),
                agreed_fee=Decimal("50000.00"),
                status=AdmissionStatus.ACTIVE,
                created_by=self.director,
                updated_by=self.director,
            )
        )
        Payment.objects.create(
            payment_number="PAY-B2A-4001",
            admission=admission,
            batch_at_payment=batch,
            amount=Decimal("10000.00"),
            payment_date=date(2026, 3, 15),
            mode=PaymentMode.CASH,
            status=PaymentStatus.POSTED,
            collected_by=self.accountant,
        )
        # Null-attribution payment must not inflate base.
        Payment.objects.create(
            payment_number="PAY-B2A-4002",
            admission=admission,
            batch_at_payment=None,
            amount=Decimal("5000.00"),
            payment_date=date(2026, 3, 16),
            mode=PaymentMode.CASH,
            status=PaymentStatus.POSTED,
            collected_by=self.accountant,
        )

        self.fixed_draft = create_entitlement_draft(
            actor=self.manager,
            agreement=self.fixed_agreement,
            period_start=date(2026, 2, 1),
            period_end=date(2026, 2, 28),
        )
        self.fixed_pending = create_entitlement_draft(
            actor=self.manager,
            agreement=self.fixed_agreement,
            period_start=date(2026, 3, 1),
            period_end=date(2026, 3, 31),
        )
        self.fixed_pending = submit_entitlement(
            actor=self.manager, entitlement=self.fixed_pending
        )
        self.percent_draft = create_entitlement_draft(
            actor=self.accountant,
            agreement=self.percent_agreement,
            period_start=date(2026, 3, 1),
            period_end=date(2026, 3, 31),
        )

        other_ag = create_agreement(
            actor=self.director,
            faculty=self.faculty,
            centre=self.centre_b,
            course=self.course_se,
            scheme="FIXED",
            fixed_amount="3000",
            effective_from=date(2026, 1, 1),
        )
        other_ag = activate_agreement(actor=self.director, agreement=other_ag)
        self.other_centre_entitlement = create_entitlement_draft(
            actor=self.director,
            agreement=other_ag,
            period_start=date(2026, 2, 1),
            period_end=date(2026, 2, 28),
        )

        cycle = create_entitlement_draft(
            actor=self.director,
            agreement=self.fixed_agreement,
            period_start=date(2026, 4, 1),
            period_end=date(2026, 4, 30),
        )
        cycle = submit_entitlement(actor=self.director, entitlement=cycle)
        self.withdrawn_number = cycle.entitlement_number
        self.withdrawn = withdraw_entitlement(
            actor=self.director, entitlement=cycle, reason="needs revision"
        )
        self.resubmitted = submit_entitlement(actor=self.director, entitlement=self.withdrawn)

    def test_matrix_scenarios(self):
        ctx = _Ctx(self)
        scenarios = build_scenarios(ctx)
        self.assertGreaterEqual(len(scenarios), 160)
        failures = []
        for sid, fn in scenarios:
            try:
                fn()
            except Exception as exc:  # noqa: BLE001
                failures.append(f"{sid}: {exc}")
        self.assertEqual(failures, [], msg="\n".join(failures[:30]))

    def test_e2e_draft_submit_withdraw(self):
        draft = create_entitlement_draft(
            actor=self.admin,
            agreement=self.fixed_agreement,
            period_start=date(2026, 6, 1),
            period_end=date(2026, 6, 30),
            notes="e2e",
        )
        self.assertEqual(draft.approval_status, "DRAFT")
        pending = submit_entitlement(actor=self.admin, entitlement=draft)
        self.assertTrue(pending.entitlement_number.startswith("FCE-"))
        back = withdraw_entitlement(
            actor=self.admin, entitlement=pending, reason="e2e withdraw"
        )
        self.assertEqual(back.approval_status, "DRAFT")
        again = submit_entitlement(actor=self.admin, entitlement=back)
        self.assertEqual(again.submission_version, 2)
        self.assertEqual(Expense.objects.count(), self.baseline_expense)

    def test_migration_0020_present(self):
        self.assertTrue(
            Path(
                "apps/finance/migrations/0020_faculty_compensation_entitlement_foundation.py"
            ).exists()
        )
        self.assertTrue(FacultyCompensationEntitlement._meta.db_table)
