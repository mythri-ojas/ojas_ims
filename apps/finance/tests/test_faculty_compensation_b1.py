"""P019-B1 Faculty Compensation Configuration foundation tests."""

from datetime import date, timedelta
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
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
    deactivate_agreement,
    resolve_applicable_agreement,
    revise_agreement,
)
from apps.finance.models import (
    Expense,
    ExpensePayment,
    FacultyCompensationAgreement,
    FacultyCompensationAgreementChangeHistory,
    FacultyCompensationAgreementSequence,
    Payment,
)


def _course(name="Spoken English", code="SE"):
    course, _ = Course.objects.get_or_create(
        name=name,
        defaults={"course_code": code, "is_active": True},
    )
    if not course.course_code:
        course.course_code = code
        course.save(update_fields=["course_code"])
    return course


def _faculty(name="Trainer One", mobile="9000111001", courses=None):
    faculty = Faculty.objects.create(
        name=name,
        mobile=mobile,
        is_active=True,
    )
    if courses:
        faculty.courses.add(*courses)
    return faculty


class FacultyCompensationB1Base(TestCase):
    def setUp(self):
        self.director = make_user(username="fca_dir", role=User.Role.DIRECTOR)
        self.admin = make_user(username="fca_admin", role=User.Role.ADMIN)
        self.manager = make_user(username="fca_mgr", role=User.Role.MANAGER)
        self.accountant = make_user(username="fca_fin", role=User.Role.FINANCE)
        self.counsellor = make_user(username="fca_coun", role=User.Role.COUNSELLOR)
        self.centre_a = create_centre(actor=self.director, code="FCA", name="FCA Centre A")
        self.centre_b = create_centre(actor=self.director, code="FCB", name="FCA Centre B")
        assign_user_to_centre(
            actor=self.director, user=self.manager, centre=self.centre_a, make_default=True
        )
        assign_user_to_centre(
            actor=self.director, user=self.accountant, centre=self.centre_a, make_default=True
        )
        self.course_se = _course("Spoken English", "SE")
        self.course_ms = _course("MS Office", "MS")
        self.course_py = _course("Python", "PY")
        self.course_sp = _course("Spanish", "SP")
        self.faculty = _faculty(
            courses=[self.course_se, self.course_ms, self.course_py, self.course_sp]
        )


class FacultyCompensationModelTests(FacultyCompensationB1Base):
    def test_create_fixed_and_percent_drafts(self):
        fixed = create_agreement(
            actor=self.director,
            faculty=self.faculty,
            centre=self.centre_a,
            course=self.course_se,
            scheme="FIXED",
            fixed_amount="10000.00",
            effective_from=date(2026, 1, 1),
        )
        percent = create_agreement(
            actor=self.director,
            faculty=self.faculty,
            centre=self.centre_a,
            course=self.course_py,
            scheme="PERCENT",
            percent_rate="40.00",
            effective_from=date(2026, 1, 1),
        )
        self.assertEqual(fixed.status, FacultyCompensationAgreement.Status.DRAFT)
        self.assertIsNone(fixed.agreement_number)
        self.assertEqual(fixed.fixed_amount, Decimal("10000.00"))
        self.assertIsNone(fixed.percent_rate)
        self.assertEqual(percent.scheme, FacultyCompensationAgreement.Scheme.PERCENT_COLLECTIONS)
        self.assertEqual(percent.percent_rate, Decimal("40.00"))
        self.assertIsNone(percent.fixed_amount)

    def test_reject_invalid_fixed_and_percent(self):
        with self.assertRaises(ValidationError):
            create_agreement(
                actor=self.director,
                faculty=self.faculty,
                centre=self.centre_a,
                course=self.course_se,
                scheme="FIXED",
                fixed_amount="0",
                effective_from=date(2026, 1, 1),
            )
        with self.assertRaises(ValidationError):
            create_agreement(
                actor=self.director,
                faculty=self.faculty,
                centre=self.centre_a,
                course=self.course_se,
                scheme="FIXED",
                fixed_amount="-10",
                effective_from=date(2026, 1, 1),
            )
        with self.assertRaises(ValidationError):
            create_agreement(
                actor=self.director,
                faculty=self.faculty,
                centre=self.centre_a,
                course=self.course_py,
                scheme="PERCENT_COLLECTIONS",
                percent_rate="0",
                effective_from=date(2026, 1, 1),
            )
        with self.assertRaises(ValidationError):
            create_agreement(
                actor=self.director,
                faculty=self.faculty,
                centre=self.centre_a,
                course=self.course_py,
                scheme="PERCENT_COLLECTIONS",
                percent_rate="100.01",
                effective_from=date(2026, 1, 1),
            )
        with self.assertRaises(ValidationError):
            create_agreement(
                actor=self.director,
                faculty=self.faculty,
                centre=self.centre_a,
                course=self.course_se,
                scheme="FIXED",
                fixed_amount="10.001",
                effective_from=date(2026, 1, 1),
            )

    def test_reject_ineligible_course_and_inverted_dates(self):
        other = _course("Unlinked Course", "UL")
        with self.assertRaises(ValidationError):
            create_agreement(
                actor=self.director,
                faculty=self.faculty,
                centre=self.centre_a,
                course=other,
                scheme="FIXED",
                fixed_amount="1000",
                effective_from=date(2026, 1, 1),
            )
        with self.assertRaises(ValidationError):
            create_agreement(
                actor=self.director,
                faculty=self.faculty,
                centre=self.centre_a,
                course=self.course_se,
                scheme="FIXED",
                fixed_amount="1000",
                effective_from=date(2026, 2, 1),
                effective_to=date(2026, 1, 1),
            )

    def test_activate_allocates_fca_and_overlap_blocked(self):
        first = create_agreement(
            actor=self.director,
            faculty=self.faculty,
            centre=self.centre_a,
            course=self.course_se,
            scheme="FIXED",
            fixed_amount="10000",
            effective_from=date(2026, 1, 1),
        )
        activate_agreement(actor=self.director, agreement=first)
        first.refresh_from_db()
        self.assertTrue(first.agreement_number.startswith("FCA-"))
        self.assertEqual(first.status, FacultyCompensationAgreement.Status.ACTIVE)
        conflict = create_agreement(
            actor=self.director,
            faculty=self.faculty,
            centre=self.centre_a,
            course=self.course_se,
            scheme="FIXED",
            fixed_amount="5500",
            effective_from=date(2026, 6, 1),
        )
        with self.assertRaises(ValidationError):
            activate_agreement(actor=self.director, agreement=conflict)
        non_overlap = create_agreement(
            actor=self.director,
            faculty=self.faculty,
            centre=self.centre_a,
            course=self.course_se,
            scheme="FIXED",
            fixed_amount="5500",
            effective_from=date(2027, 1, 1),
            effective_to=date(2027, 12, 31),
        )
        # Still overlaps open-ended first — blocked
        with self.assertRaises(ValidationError):
            activate_agreement(actor=self.director, agreement=non_overlap)
        revise_agreement(
            actor=self.director,
            agreement=first,
            scheme="FIXED",
            fixed_amount="10000",
            effective_from=date(2026, 1, 1),
            effective_to=date(2026, 12, 31),
            reason="Close first year",
        )
        activate_agreement(actor=self.director, agreement=non_overlap)
        non_overlap.refresh_from_db()
        self.assertEqual(non_overlap.status, FacultyCompensationAgreement.Status.ACTIVE)

    def test_deactivate_and_history_and_resolve(self):
        row = create_agreement(
            actor=self.manager,
            faculty=self.faculty,
            centre=self.centre_a,
            course=self.course_ms,
            scheme="FIXED",
            fixed_amount="5500",
            effective_from=date(2026, 3, 1),
            effective_to=date(2026, 12, 31),
        )
        activate_agreement(actor=self.manager, agreement=row)
        deactivate_agreement(actor=self.manager, agreement=row, reason="No longer used")
        row.refresh_from_db()
        self.assertEqual(row.status, FacultyCompensationAgreement.Status.CANCELLED)
        events = list(
            FacultyCompensationAgreementChangeHistory.objects.filter(agreement=row).values_list(
                "event_type", flat=True
            )
        )
        self.assertEqual(events, ["CREATED", "ACTIVATED", "DEACTIVATED"])
        self.assertIsNone(
            resolve_applicable_agreement(
                faculty_id=self.faculty.pk,
                course_id=self.course_ms.pk,
                centre_id=self.centre_a.pk,
                on_date=date(2026, 6, 1),
            )
        )

    def test_financial_separation(self):
        before_expense = Expense.objects.count()
        before_payment = Payment.objects.count()
        before_epay = ExpensePayment.objects.count()
        row = create_agreement(
            actor=self.director,
            faculty=self.faculty,
            centre=self.centre_a,
            course=self.course_sp,
            scheme="PERCENT_COLLECTIONS",
            percent_rate="50",
            effective_from=date(2026, 1, 1),
        )
        activate_agreement(actor=self.director, agreement=row)
        self.assertEqual(Expense.objects.count(), before_expense)
        self.assertEqual(Payment.objects.count(), before_payment)
        self.assertEqual(ExpensePayment.objects.count(), before_epay)


class FacultyCompensationPermissionViewTests(FacultyCompensationB1Base):
    def test_roles_and_centre_isolation(self):
        row = create_agreement(
            actor=self.director,
            faculty=self.faculty,
            centre=self.centre_b,
            course=self.course_py,
            scheme="PERCENT_COLLECTIONS",
            percent_rate="40",
            effective_from=date(2026, 1, 1),
        )
        list_url = reverse("faculty_compensation_agreement_list")
        detail_url = reverse("faculty_compensation_agreement_detail", args=[row.pk])
        create_url = reverse("faculty_compensation_agreement_create")

        self.client.force_login(self.counsellor)
        self.assertEqual(self.client.get(list_url).status_code, 403)

        self.client.force_login(self.accountant)
        self.assertEqual(self.client.get(list_url).status_code, 200)
        self.assertEqual(self.client.get(create_url).status_code, 403)
        # Accountant authorized only for centre_a — centre_b detail denied
        self.assertEqual(self.client.get(detail_url).status_code, 404)

        self.client.force_login(self.manager)
        self.assertEqual(self.client.get(detail_url).status_code, 404)
        self.assertEqual(self.client.get(create_url).status_code, 200)

        self.client.force_login(self.director)
        self.assertEqual(self.client.get(detail_url).status_code, 200)

    def test_register_filters_and_synthetic_examples(self):
        create_agreement(
            actor=self.director,
            faculty=self.faculty,
            centre=self.centre_a,
            course=self.course_se,
            scheme="FIXED",
            fixed_amount="10000",
            effective_from=date(2026, 1, 1),
        )
        create_agreement(
            actor=self.director,
            faculty=self.faculty,
            centre=self.centre_a,
            course=self.course_ms,
            scheme="FIXED",
            fixed_amount="5500",
            effective_from=date(2026, 1, 1),
        )
        create_agreement(
            actor=self.director,
            faculty=self.faculty,
            centre=self.centre_a,
            course=self.course_py,
            scheme="PERCENT_COLLECTIONS",
            percent_rate="40",
            effective_from=date(2026, 1, 1),
        )
        create_agreement(
            actor=self.director,
            faculty=self.faculty,
            centre=self.centre_a,
            course=self.course_sp,
            scheme="PERCENT_COLLECTIONS",
            percent_rate="50",
            effective_from=date(2026, 1, 1),
        )
        self.client.force_login(self.director)
        resp = self.client.get(
            reverse("faculty_compensation_agreement_list"),
            {"scheme": "FIXED", "status": "DRAFT"},
        )
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Spoken English")
        self.assertContains(resp, "MS Office")
        self.assertNotContains(resp, "Python")
        self.assertContains(resp, "Total Configurations")
        self.assertContains(resp, "not payable")

    def test_orm_register_bounded(self):
        used = set(Course.objects.values_list("course_code", flat=True))
        for i in range(30):
            code = None
            for a in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
                for b in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
                    candidate = f"{a}{b}"
                    if candidate not in used:
                        code = candidate
                        used.add(candidate)
                        break
                if code:
                    break
            self.assertIsNotNone(code)
            course = Course.objects.create(
                name=f"ORM Course {i}", course_code=code, is_active=True
            )
            self.faculty.courses.add(course)
            create_agreement(
                actor=self.director,
                faculty=self.faculty,
                centre=self.centre_a,
                course=course,
                scheme="FIXED",
                fixed_amount="1000",
                effective_from=date(2026, 1, 1),
            )
        self.client.force_login(self.director)
        with CaptureQueriesContext(connection) as ctx:
            resp = self.client.get(reverse("faculty_compensation_agreement_list"))
        self.assertEqual(resp.status_code, 200)
        self.assertLessEqual(len(ctx), 25)


class FacultyCompensationMigrationPresenceTests(TestCase):
    def test_models_and_sequence_present(self):
        self.assertTrue(FacultyCompensationAgreement._meta.db_table)
        self.assertTrue(FacultyCompensationAgreementSequence._meta.db_table)
        names = {c.name for c in FacultyCompensationAgreement._meta.constraints}
        self.assertIn("finance_fca_scheme_fields_consistent", names)
        self.assertIn("finance_fca_effective_range_valid", names)
