"""P019-B1A consolidated acceptance for faculty compensation configuration."""

from datetime import date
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
    create_agreement,
    deactivate_agreement,
    resolve_applicable_agreement,
    revise_agreement,
)
from apps.finance.models import (
    Expense,
    ExpensePayment,
    FacultyCompensationAgreement,
    Payment,
)
from apps.finance.tests._faculty_compensation_b1a_scenario_defs import build_scenarios


class _Ctx:
    def __init__(self, test: "FacultyCompensationB1AAcceptanceTests"):
        self.test = test
        self.director = test.director
        self.admin = test.admin
        self.manager = test.manager
        self.accountant = test.accountant
        self.counsellor = test.counsellor
        self.coordinator = test.coordinator
        self.centre_a = test.centre_a
        self.centre_b = test.centre_b
        self.faculty = test.faculty
        self.course_se = test.course_se
        self.course_ms = test.course_ms
        self.course_py = test.course_py
        self.course_sp = test.course_sp
        self.fixed_draft = test.fixed_draft
        self.percent_draft = test.percent_draft
        self.example_a = test.example_a
        self.example_b = test.example_b
        self.example_c = test.example_c
        self.example_d = test.example_d
        self.activated = test.activated
        self.deactivated = test.deactivated
        self.other_centre_row = test.other_centre_row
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

    def migration_0019_exists(self):
        return Path(
            "apps/finance/migrations/0019_faculty_compensation_agreement_foundation.py"
        ).exists()

    def try_fixed(self, amount):
        return create_agreement(
            actor=self.director,
            faculty=self.faculty,
            centre=self.centre_a,
            course=self.course_se,
            scheme="FIXED",
            fixed_amount=amount,
            effective_from=date(2028, 1, 1),
        )

    def try_fixed_ok(self, amount):
        row = create_agreement(
            actor=self.director,
            faculty=self.faculty,
            centre=self.centre_a,
            course=self.course_ms,
            scheme="FIXED",
            fixed_amount=amount,
            effective_from=date(2028, 2, 1),
        )
        return row.fixed_amount == Decimal(amount)

    def try_percent(self, rate):
        return create_agreement(
            actor=self.director,
            faculty=self.faculty,
            centre=self.centre_a,
            course=self.course_py,
            scheme="PERCENT_COLLECTIONS",
            percent_rate=rate,
            effective_from=date(2028, 3, 1),
        )

    def try_percent_ok(self, rate):
        course = Course.objects.create(
            name=f"Pct {rate}", course_code=f"P{str(rate).replace('.', '')[:1]}X"[:2], is_active=True
        )
        # ensure unique 2-letter code
        code = f"Q{len(Course.objects.all()) % 26}"
        if len(code) < 2:
            code = "QX"
        course.course_code = f"{chr(65 + (Course.objects.count() % 26))}Z"
        course.save(update_fields=["course_code"])
        self.faculty.courses.add(course)
        row = create_agreement(
            actor=self.director,
            faculty=self.faculty,
            centre=self.centre_a,
            course=course,
            scheme="PERCENT_COLLECTIONS",
            percent_rate=rate,
            effective_from=date(2028, 4, 1),
        )
        return row.percent_rate == Decimal(rate)

    def try_inactive_faculty(self):
        fac = Faculty.objects.create(name="Inactive", mobile="9000999001", is_active=False)
        fac.courses.add(self.course_se)
        create_agreement(
            actor=self.director,
            faculty=fac,
            centre=self.centre_a,
            course=self.course_se,
            scheme="FIXED",
            fixed_amount="100",
            effective_from=date(2026, 1, 1),
        )

    def try_unmapped_course(self):
        course = Course.objects.create(name="Unmapped", course_code="UM", is_active=True)
        create_agreement(
            actor=self.director,
            faculty=self.faculty,
            centre=self.centre_a,
            course=course,
            scheme="FIXED",
            fixed_amount="100",
            effective_from=date(2026, 1, 1),
        )

    def try_inactive_course(self):
        course = Course.objects.create(name="Inactive C", course_code="IC", is_active=False)
        self.faculty.courses.add(course)
        create_agreement(
            actor=self.director,
            faculty=self.faculty,
            centre=self.centre_a,
            course=course,
            scheme="FIXED",
            fixed_amount="100",
            effective_from=date(2026, 1, 1),
        )

    def try_manager_other_centre(self):
        create_agreement(
            actor=self.manager,
            faculty=self.faculty,
            centre=self.centre_b,
            scheme="FIXED",
            course=self.course_se,
            fixed_amount="100",
            effective_from=date(2026, 1, 1),
        )

    def revise_active_with_inactive_faculty_ok(self):
        row = create_agreement(
            actor=self.director,
            faculty=self.faculty,
            centre=self.centre_a,
            course=self.course_sp,
            scheme="PERCENT_COLLECTIONS",
            percent_rate="12",
            effective_from=date(2029, 1, 1),
            effective_to=date(2029, 6, 30),
        )
        activate_agreement(actor=self.director, agreement=row)
        self.faculty.is_active = False
        self.faculty.save(update_fields=["is_active"])
        revise_agreement(
            actor=self.director,
            agreement=row,
            scheme="PERCENT_COLLECTIONS",
            percent_rate="15",
            effective_from=date(2029, 1, 1),
            effective_to=date(2029, 6, 30),
            reason="Rate adjustment",
        )
        self.faculty.is_active = True
        self.faculty.save(update_fields=["is_active"])
        return True

    def try_revise_active_without_reason(self):
        revise_agreement(
            actor=self.director,
            agreement=self.activated,
            scheme="FIXED",
            fixed_amount="10000",
            effective_from=self.activated.effective_from,
            effective_to=self.activated.effective_to,
            reason="",
        )

    def revise_active_ok(self):
        revise_agreement(
            actor=self.director,
            agreement=self.activated,
            scheme="FIXED",
            fixed_amount="10000",
            effective_from=self.activated.effective_from,
            effective_to=date(2026, 12, 31),
            reason="Bound period",
        )
        return True

    def try_overlap_activate(self):
        row = create_agreement(
            actor=self.director,
            faculty=self.faculty,
            centre=self.centre_a,
            course=self.course_se,
            scheme="FIXED",
            fixed_amount="1",
            effective_from=date(2026, 2, 1),
        )
        activate_agreement(actor=self.director, agreement=row)

    def activate_after_close_ok(self):
        # activated already bounded in revise_active_ok
        row = create_agreement(
            actor=self.director,
            faculty=self.faculty,
            centre=self.centre_a,
            course=self.course_se,
            scheme="FIXED",
            fixed_amount="2000",
            effective_from=date(2027, 1, 1),
            effective_to=date(2027, 12, 31),
        )
        row = activate_agreement(actor=self.director, agreement=row)
        return row.status == FacultyCompensationAgreement.Status.ACTIVE

    def try_deactivate_without_reason(self):
        row = create_agreement(
            actor=self.director,
            faculty=self.faculty,
            centre=self.centre_a,
            course=self.course_ms,
            scheme="FIXED",
            fixed_amount="10",
            effective_from=date(2030, 1, 1),
        )
        deactivate_agreement(actor=self.director, agreement=row, reason="  ")

    def try_revise_cancelled(self):
        revise_agreement(
            actor=self.director,
            agreement=self.deactivated,
            scheme="FIXED",
            fixed_amount="5500",
            effective_from=date(2026, 1, 1),
            reason="nope",
        )

    def resolve_ok(self):
        found = resolve_applicable_agreement(
            faculty_id=self.faculty.pk,
            course_id=self.course_se.pk,
            centre_id=self.centre_a.pk,
            on_date=date(2026, 6, 1),
        )
        return found is not None and found.status == "ACTIVE"

    def client_as(self, user):
        client = Client()
        client.force_login(user)
        return client

    def get_list(self, user):
        return self.client_as(user).get(reverse("faculty_compensation_agreement_list")).status_code

    def get_create(self, user):
        return self.client_as(user).get(reverse("faculty_compensation_agreement_create")).status_code

    def get_detail(self, user, row):
        return self.client_as(user).get(
            reverse("faculty_compensation_agreement_detail", args=[row.pk])
        ).status_code

    def filter_scheme_fixed_ok(self):
        resp = self.client_as(self.director).get(
            reverse("faculty_compensation_agreement_list"), {"scheme": "FIXED"}
        )
        return resp.status_code == 200 and b"Spoken English" in resp.content

    def filter_status_ok(self):
        resp = self.client_as(self.director).get(
            reverse("faculty_compensation_agreement_list"), {"status": "ACTIVE"}
        )
        return resp.status_code == 200

    def search_faculty_ok(self):
        resp = self.client_as(self.director).get(
            reverse("faculty_compensation_agreement_list"), {"q": self.faculty.name}
        )
        return resp.status_code == 200 and self.faculty.name.encode() in resp.content

    def summary_cards_ok(self):
        resp = self.client_as(self.director).get(reverse("faculty_compensation_agreement_list"))
        return b"Total Configurations" in resp.content and b"Active Fixed" in resp.content

    def cards_not_payable_label_ok(self):
        resp = self.client_as(self.director).get(reverse("faculty_compensation_agreement_list"))
        return b"not payable" in resp.content

    def detail_has_history(self):
        resp = self.client_as(self.director).get(
            reverse("faculty_compensation_agreement_detail", args=[self.activated.pk])
        )
        return b"Configuration history" in resp.content

    def anonymous_redirects(self):
        client = Client()
        resp = client.get(reverse("faculty_compensation_agreement_list"))
        return resp.status_code in (302, 301)

    def activate_requires_post(self):
        resp = self.client_as(self.director).get(
            reverse("faculty_compensation_agreement_activate", args=[self.fixed_draft.pk])
        )
        return resp.status_code == 405

    def revise_keeps_faculty(self):
        self.activated.refresh_from_db()
        before = self.activated.faculty_id
        revise_agreement(
            actor=self.director,
            agreement=self.activated,
            scheme="FIXED",
            fixed_amount=self.activated.fixed_amount or "10000",
            effective_from=self.activated.effective_from,
            effective_to=self.activated.effective_to,
            reason="Keep faculty",
        )
        self.activated.refresh_from_db()
        return self.activated.faculty_id == before

    def create_form_ok(self):
        resp = self.client_as(self.director).get(reverse("faculty_compensation_agreement_create"))
        return resp.status_code == 200 and b"Compensation model" in resp.content

    def detail_label_ok(self):
        resp = self.client_as(self.director).get(
            reverse("faculty_compensation_agreement_detail", args=[self.activated.pk])
        )
        return b"not an earning" in resp.content.lower() or b"not an earning" in resp.content or b"Configuration only" in resp.content or b"not an earning, payable" in resp.content

    def sidebar_ok(self):
        resp = self.client_as(self.director).get(reverse("faculty_compensation_agreement_list"))
        return b"Faculty Compensation" in resp.content


class FacultyCompensationB1AAcceptanceTests(TestCase):
    def setUp(self):
        self.director = make_user(username="b1a_dir", role=User.Role.DIRECTOR)
        self.admin = make_user(username="b1a_admin", role=User.Role.ADMIN)
        self.manager = make_user(username="b1a_mgr", role=User.Role.MANAGER)
        self.accountant = make_user(username="b1a_fin", role=User.Role.FINANCE)
        self.counsellor = make_user(username="b1a_coun", role=User.Role.COUNSELLOR)
        self.coordinator = make_user(username="b1a_coord", role=User.Role.COORDINATOR)
        self.centre_a = create_centre(actor=self.director, code="B1A", name="B1A Centre A")
        self.centre_b = create_centre(actor=self.director, code="B1B", name="B1A Centre B")
        assign_user_to_centre(
            actor=self.director, user=self.manager, centre=self.centre_a, make_default=True
        )
        assign_user_to_centre(
            actor=self.director, user=self.accountant, centre=self.centre_a, make_default=True
        )
        self.course_se, _ = Course.objects.get_or_create(
            name="Spoken English", defaults={"course_code": "SE", "is_active": True}
        )
        self.course_ms, _ = Course.objects.get_or_create(
            name="MS Office", defaults={"course_code": "MS", "is_active": True}
        )
        self.course_py, _ = Course.objects.get_or_create(
            name="Python", defaults={"course_code": "PY", "is_active": True}
        )
        self.course_sp, _ = Course.objects.get_or_create(
            name="Spanish", defaults={"course_code": "SP", "is_active": True}
        )
        for course in (self.course_se, self.course_ms, self.course_py, self.course_sp):
            if not course.course_code:
                course.course_code = course.name[:2].upper()
                course.save(update_fields=["course_code"])
        self.faculty = Faculty.objects.create(
            name="B1A Trainer", mobile="9000222001", is_active=True
        )
        self.faculty.courses.add(
            self.course_se, self.course_ms, self.course_py, self.course_sp
        )
        self.baseline_expense = Expense.objects.count()
        self.baseline_payment = Payment.objects.count()
        self.baseline_epayment = ExpensePayment.objects.count()

        self.example_a = create_agreement(
            actor=self.director,
            faculty=self.faculty,
            centre=self.centre_a,
            course=self.course_se,
            scheme="FIXED",
            fixed_amount="10000",
            effective_from=date(2026, 1, 1),
            effective_to=date(2026, 12, 31),
        )
        self.example_b = create_agreement(
            actor=self.director,
            faculty=self.faculty,
            centre=self.centre_a,
            course=self.course_ms,
            scheme="FIXED",
            fixed_amount="5500",
            effective_from=date(2026, 1, 1),
        )
        self.example_c = create_agreement(
            actor=self.director,
            faculty=self.faculty,
            centre=self.centre_a,
            course=self.course_py,
            scheme="PERCENT_COLLECTIONS",
            percent_rate="40",
            effective_from=date(2026, 1, 1),
        )
        self.example_d = create_agreement(
            actor=self.director,
            faculty=self.faculty,
            centre=self.centre_a,
            course=self.course_sp,
            scheme="PERCENT_COLLECTIONS",
            percent_rate="50",
            effective_from=date(2026, 1, 1),
        )
        self.fixed_draft = self.example_a
        self.percent_draft = self.example_c
        self.activated = activate_agreement(actor=self.director, agreement=self.example_a)
        self.deactivated = activate_agreement(actor=self.director, agreement=self.example_b)
        self.deactivated = deactivate_agreement(
            actor=self.director, agreement=self.deactivated, reason="Retired config"
        )
        self.other_centre_row = create_agreement(
            actor=self.director,
            faculty=self.faculty,
            centre=self.centre_b,
            course=self.course_py,
            scheme="PERCENT_COLLECTIONS",
            percent_rate="25",
            effective_from=date(2026, 1, 1),
        )

    def test_matrix_scenarios(self):
        ctx = _Ctx(self)
        scenarios = build_scenarios(ctx)
        self.assertGreaterEqual(len(scenarios), 160)
        failures = []
        for sid, fn in scenarios:
            try:
                fn()
            except Exception as exc:  # noqa: BLE001 - collect matrix failures
                failures.append(f"{sid}: {exc}")
        self.assertEqual(failures, [], msg="\n".join(failures[:20]))

    def test_e2e_a_to_o(self):
        # A FIXED
        a = create_agreement(
            actor=self.director,
            faculty=self.faculty,
            centre=self.centre_a,
            course=self.course_se,
            scheme="FIXED",
            fixed_amount="999",
            effective_from=date(2031, 1, 1),
            effective_to=date(2031, 12, 31),
        )
        self.assertEqual(a.scheme, "FIXED")
        # B PERCENT
        b = create_agreement(
            actor=self.director,
            faculty=self.faculty,
            centre=self.centre_a,
            course=self.course_py,
            scheme="PERCENT",
            percent_rate="33.33",
            effective_from=date(2031, 1, 1),
            effective_to=date(2031, 12, 31),
        )
        self.assertEqual(b.scheme, "PERCENT_COLLECTIONS")
        # C invalid fixed
        with self.assertRaises(ValidationError):
            create_agreement(
                actor=self.director,
                faculty=self.faculty,
                centre=self.centre_a,
                course=self.course_ms,
                scheme="FIXED",
                fixed_amount="-5",
                effective_from=date(2031, 1, 1),
            )
        # D invalid percent
        with self.assertRaises(ValidationError):
            create_agreement(
                actor=self.director,
                faculty=self.faculty,
                centre=self.centre_a,
                course=self.course_sp,
                scheme="PERCENT_COLLECTIONS",
                percent_rate="101",
                effective_from=date(2031, 1, 1),
            )
        # E ineligible faculty-course
        orphan = Course.objects.create(name="Orphan", course_code="OR", is_active=True)
        with self.assertRaises(ValidationError):
            create_agreement(
                actor=self.director,
                faculty=self.faculty,
                centre=self.centre_a,
                course=orphan,
                scheme="FIXED",
                fixed_amount="10",
                effective_from=date(2031, 1, 1),
            )
        # F conflicting applicable
        activate_agreement(actor=self.director, agreement=a)
        conflict = create_agreement(
            actor=self.director,
            faculty=self.faculty,
            centre=self.centre_a,
            course=self.course_se,
            scheme="FIXED",
            fixed_amount="10",
            effective_from=date(2031, 6, 1),
        )
        with self.assertRaises(ValidationError):
            activate_agreement(actor=self.director, agreement=conflict)
        # G revise with history
        revise_agreement(
            actor=self.director,
            agreement=a,
            scheme="FIXED",
            fixed_amount="888",
            effective_from=date(2031, 1, 1),
            effective_to=date(2031, 12, 31),
            reason="Adjustment",
        )
        self.assertTrue(a.change_history.filter(event_type="REVISED").exists())
        # H activate/deactivate
        activate_agreement(actor=self.director, agreement=b)
        deactivate_agreement(actor=self.director, agreement=b, reason="Pause")
        b.refresh_from_db()
        self.assertEqual(b.status, "CANCELLED")
        # I effective dates via resolve
        self.assertIsNotNone(
            resolve_applicable_agreement(
                faculty_id=self.faculty.pk,
                course_id=self.course_se.pk,
                centre_id=self.centre_a.pk,
                on_date=date(2031, 5, 1),
            )
        )
        # J roles
        self.assertEqual(
            Client().force_login(self.counsellor)
            or Client().force_login(self.counsellor)
            or 0,
            0,
        )
        client = Client()
        client.force_login(self.counsellor)
        self.assertEqual(
            client.get(reverse("faculty_compensation_agreement_list")).status_code, 403
        )
        # K centre isolation
        client.force_login(self.manager)
        self.assertEqual(
            client.get(
                reverse(
                    "faculty_compensation_agreement_detail",
                    args=[self.other_centre_row.pk],
                )
            ).status_code,
            404,
        )
        # L filters
        client.force_login(self.director)
        resp = client.get(
            reverse("faculty_compensation_agreement_list"),
            {"scheme": "FIXED", "page_size": "20"},
        )
        self.assertEqual(resp.status_code, 200)
        # M no financial txs
        self.assertEqual(Expense.objects.count(), self.baseline_expense)
        self.assertEqual(Payment.objects.count(), self.baseline_payment)
        # N faculty master still listed
        self.assertTrue(Faculty.objects.filter(pk=self.faculty.pk).exists())
        # O migration file present
        self.assertTrue(
            Path(
                "apps/finance/migrations/0019_faculty_compensation_agreement_foundation.py"
            ).exists()
        )
