"""P019-B6 faculty compensation dashboard integration."""

from __future__ import annotations

from datetime import date, datetime, time
from decimal import Decimal
from zoneinfo import ZoneInfo

from django.db import connection
from django.test import Client, TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import User
from apps.core.centre_memberships import assign_user_to_centre, revoke_centre_membership
from apps.core.centres import create_centre
from apps.core.dashboard import build_dashboard_context
from apps.core.models import UserCentreMembership
from apps.courses.models import Course
from apps.enquiries.tests.factories import make_user
from apps.faculty.models import Faculty
from apps.finance.faculty_compensation_agreements import (
    activate_agreement,
    business_today,
    create_agreement,
)
from apps.finance.faculty_compensation_dashboard import (
    FACULTY_DASHBOARD_QUERY_BUDGET,
    build_faculty_compensation_dashboard_context,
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
from apps.finance.faculty_compensation_reports import current_approved_obligations
from apps.finance.models import (
    Expense,
    ExpensePayment,
    FacultyCompensationEntitlement,
    FacultyCompensationPayout,
    Payment,
)

IST = ZoneInfo("Asia/Kolkata")


class FacultyCompensationDashboardB6Base(TestCase):
    def setUp(self):
        self.director = make_user(username="fc6_dir", role=User.Role.DIRECTOR)
        self.admin = make_user(username="fc6_admin", role=User.Role.ADMIN)
        self.manager = make_user(username="fc6_mgr", role=User.Role.MANAGER)
        self.accountant = make_user(username="fc6_fin", role=User.Role.FINANCE)
        self.counsellor = make_user(username="fc6_cou", role=User.Role.COUNSELLOR)
        self.centre_a = create_centre(actor=self.director, code="F6A", name="F6 Centre A")
        self.centre_b = create_centre(actor=self.director, code="F6B", name="F6 Centre B")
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
        self.client = Client()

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

    def _pending(self, faculty, amount="7000", period_day=20, centre=None):
        ag = self._agreement(faculty, amount=amount, centre=centre)
        draft = create_entitlement_draft(
            actor=self.manager,
            agreement=ag,
            period_start=date(2026, 3, period_day),
            period_end=date(2026, 3, period_day),
        )
        return submit_entitlement(actor=self.manager, entitlement=draft)

    def _cards(self, ctx):
        return {c["key"]: c for c in ctx["faculty_comp_financial_cards"]}

    def _actions(self, ctx):
        return {c["key"]: c for c in ctx["faculty_comp_action_centre"]}


class FacultyCompensationDashboardVisibilityTests(FacultyCompensationDashboardB6Base):
    def test_counsellor_section_hidden_not_zero(self):
        ctx = build_faculty_compensation_dashboard_context(self.counsellor)
        self.assertFalse(ctx["faculty_comp_overview_available"])
        self.assertEqual(ctx["faculty_comp_financial_cards"], [])
        dash = build_dashboard_context(user=self.counsellor)
        self.assertFalse(dash["faculty_comp_overview_available"])
        self.client.force_login(self.counsellor)
        html = self.client.get(reverse("dashboard")).content.decode()
        self.assertNotIn("Faculty Compensation Overview", html)
        self.assertIn("Total Admissions", html)

    def test_director_sees_overview(self):
        fac = self._faculty("Visible Fac", "9100000001")
        self._approved(fac, "1000", 1)
        self.client.force_login(self.director)
        response = self.client.get(reverse("dashboard"))
        self.assertEqual(response.status_code, 200)
        html = response.content.decode()
        self.assertIn("Faculty Compensation Overview", html)
        self.assertIn("Faculty Compensation Action Centre", html)
        self.assertIn("Monthly Compensation Trend", html)
        self.assertIn("Current Settlement Distribution", html)
        self.assertIn("Expense Overview", html)
        self.assertIn("Total Admissions", html)


class FacultyCompensationDashboardReconciliationTests(FacultyCompensationDashboardB6Base):
    def test_mandatory_financial_reconciliation(self):
        fa = self._faculty("Fac A", "9100000011")
        fb = self._faculty("Fac B", "9100000012")
        fc = self._faculty("Fac C", "9100000013")
        fd = self._faculty("Fac D", "9100000014")
        ea = self._approved(fa, "10000", 1)
        eb = self._approved(fb, "15000", 2)
        ec = self._approved(fc, "8000", 3)
        self._approved(fd, "12000", 4)
        record_faculty_payout(
            actor=self.accountant,
            entitlement=ea,
            amount="6000",
            mode="CASH",
            payment_date=business_today(),
        )
        pb = record_faculty_payout(
            actor=self.accountant,
            entitlement=eb,
            amount="15000",
            mode="CASH",
            payment_date=business_today(),
        )
        record_faculty_payout(
            actor=self.accountant,
            entitlement=ec,
            amount="3000",
            mode="CASH",
            payment_date=business_today(),
        )
        fp = self._faculty("Fac Pending", "9100000015")
        self._pending(fp, "7000", 21)

        ctx = build_faculty_compensation_dashboard_context(self.director)
        cards = self._cards(ctx)
        dist = ctx["faculty_comp_settlement_distribution"]
        self.assertEqual(dist["approved"], Decimal("45000.00"))
        self.assertEqual(dist["settled"], Decimal("24000.00"))
        self.assertEqual(dist["outstanding"], Decimal("21000.00"))
        self.assertTrue(dist["reconciles"])
        self.assertEqual(cards["fc_current_outstanding"]["amount"], Decimal("21000.00"))
        self.assertEqual(cards["fc_unpaid_count"]["count"], 1)
        self.assertEqual(cards["fc_partial_count"]["count"], 2)
        self.assertEqual(cards["fc_pending_approval"]["amount"], Decimal("7000.00"))
        snap = current_approved_obligations(self.director)
        self.assertEqual(snap.fully_paid_count, 1)
        self.assertEqual(snap.pending_approval_count, 1)
        # Pending must not inflate approved/outstanding.
        self.assertEqual(snap.approved_amount, Decimal("45000.00"))

        reverse_faculty_payout(actor=self.director, payout=pb, reason="B reverse")
        ctx2 = build_faculty_compensation_dashboard_context(self.director)
        cards2 = self._cards(ctx2)
        dist2 = ctx2["faculty_comp_settlement_distribution"]
        self.assertEqual(dist2["approved"], Decimal("45000.00"))
        self.assertEqual(dist2["settled"], Decimal("9000.00"))
        self.assertEqual(dist2["outstanding"], Decimal("36000.00"))
        self.assertEqual(cards2["fc_unpaid_count"]["count"], 2)
        self.assertEqual(cards2["fc_partial_count"]["count"], 2)
        self.assertEqual(cards2["fc_pending_approval"]["amount"], Decimal("7000.00"))
        self.assertEqual(
            ctx2["faculty_comp_reversal_month"]["reversals"], Decimal("15000.00")
        )
        actions = self._actions(ctx2)
        self.assertEqual(actions["fc_action_reversals"]["count"], 1)
        self.assertEqual(Expense.objects.count(), 0)
        self.assertEqual(ExpensePayment.objects.count(), 0)

    def test_cross_period_outstanding_independent_of_month_activity(self):
        fac = self._faculty("Cross Fac", "9100000020")
        ent = self._approved(fac, "10000", 10)
        nov = date(2026, 11, 15)
        payout = record_faculty_payout(
            actor=self.director,
            entitlement=ent,
            amount="10000",
            mode="CASH",
            payment_date=nov,
            backdate_reason="Nov payout for cross-month test",
        )
        reverse_faculty_payout(actor=self.director, payout=payout, reason="Dec reverse")
        dec_dt = timezone.make_aware(datetime(2026, 12, 5, 12, 0), IST)
        FacultyCompensationPayout.objects.filter(pk=payout.pk).update(reversed_at=dec_dt)

        as_of = date(2026, 12, 6)
        ctx = build_faculty_compensation_dashboard_context(self.director, as_of=as_of)
        cards = self._cards(ctx)
        # Current outstanding includes earlier approved obligation.
        self.assertEqual(cards["fc_current_outstanding"]["amount"], Decimal("10000.00"))
        # Current-month valid payouts exclude reversed Nov payout (POSTED only).
        self.assertEqual(cards["fc_valid_payouts_month"]["amount"], Decimal("0.00"))
        self.assertEqual(ctx["faculty_comp_reversal_month"]["reversals"], Decimal("10000.00"))
        self.assertEqual(len(ctx["faculty_comp_monthly_trend"]), 6)


class FacultyCompensationDashboardCentreTests(FacultyCompensationDashboardB6Base):
    def test_centre_isolation_and_revocation(self):
        fa = self._faculty("Centre A Fac", "9100000031")
        fb = self._faculty("Centre B Fac", "9100000032")
        self._approved(fa, "1000", 1, centre=self.centre_a)
        mgr_b = make_user(username="fc6_mgr_b", role=User.Role.MANAGER)
        assign_user_to_centre(
            actor=self.director, user=mgr_b, centre=self.centre_b, make_default=True
        )
        # Manager B drafts; Admin still needs membership on B to approve — use director.
        ag = create_agreement(
            actor=self.director,
            faculty=fb,
            centre=self.centre_b,
            course=self.course,
            scheme="FIXED",
            fixed_amount="5000",
            effective_from=date(2026, 1, 1),
            effective_to=date(2026, 12, 31),
        )
        ag = activate_agreement(actor=self.director, agreement=ag)
        draft = create_entitlement_draft(
            actor=mgr_b,
            agreement=ag,
            period_start=date(2026, 2, 5),
            period_end=date(2026, 2, 5),
        )
        pending = submit_entitlement(actor=mgr_b, entitlement=draft)
        approve_entitlement(actor=self.director, entitlement=pending)

        ctx_dir = build_faculty_compensation_dashboard_context(self.director)
        dist = ctx_dir["faculty_comp_settlement_distribution"]
        self.assertEqual(dist["approved"], Decimal("6000.00"))

        ctx_fin = build_faculty_compensation_dashboard_context(self.accountant)
        dist_fin = ctx_fin["faculty_comp_settlement_distribution"]
        self.assertEqual(dist_fin["approved"], Decimal("1000.00"))

        membership = UserCentreMembership.objects.get(
            user=self.accountant, centre=self.centre_a, is_active=True
        )
        revoke_centre_membership(membership, actor=self.director)
        ctx_revoked = build_faculty_compensation_dashboard_context(self.accountant)
        dist_rev = ctx_revoked["faculty_comp_settlement_distribution"]
        self.assertEqual(dist_rev["approved"], Decimal("0.00"))


class FacultyCompensationDashboardPreservationTests(FacultyCompensationDashboardB6Base):
    def test_existing_kpis_and_sections_preserved(self):
        dash = build_dashboard_context(user=self.director)
        keys = [k["key"] for k in dash["kpis"]]
        self.assertEqual(
            keys,
            [
                "total_admissions",
                "total_enquiries",
                "ongoing_batches",
                "new_enquiries",
                "enquiry_follow_ups",
                "dues_follow_ups",
            ],
        )
        self.assertTrue(dash["expense_overview_available"])
        self.assertTrue(dash["faculty_comp_overview_available"])

    def test_get_dashboard_immutable(self):
        fac = self._faculty("Immutable Fac", "9100000040")
        ent = self._approved(fac, "500", 1)
        before_ent = FacultyCompensationEntitlement.objects.count()
        before_pay = FacultyCompensationPayout.objects.count()
        before_exp = Expense.objects.count()
        before_stud = Payment.objects.count()
        self.client.force_login(self.director)
        self.client.get(reverse("dashboard"))
        self.assertEqual(FacultyCompensationEntitlement.objects.count(), before_ent)
        self.assertEqual(FacultyCompensationPayout.objects.count(), before_pay)
        self.assertEqual(Expense.objects.count(), before_exp)
        self.assertEqual(Payment.objects.count(), before_stud)
        self.assertEqual(ent.approval_status, "APPROVED")


class FacultyCompensationDashboardOrmTests(FacultyCompensationDashboardB6Base):
    def test_query_budget_bounded(self):
        with CaptureQueriesContext(connection) as empty_cap:
            empty_ctx = build_dashboard_context(user=self.director)
        self.assertLessEqual(len(empty_cap), empty_ctx["dashboard_query_budget"] + 20)

        for i in range(10):
            fac = self._faculty(f"ORM Fac {i}", f"91100000{i:02d}")
            ent = self._approved(fac, "100", i + 1 if i < 28 else 28)
            record_faculty_payout(
                actor=self.accountant,
                entitlement=ent,
                amount="40",
                mode="CASH",
                payment_date=business_today(),
            )

        with CaptureQueriesContext(connection) as pop_cap:
            pop_ctx = build_dashboard_context(user=self.director)
        self.assertLessEqual(len(pop_cap), pop_ctx["dashboard_query_budget"] + 20)
        # P020-B5 adds unified overview queries; growth must stay bounded (not N×rows).
        self.assertLessEqual(len(pop_cap), len(empty_cap) + 80)

        with CaptureQueriesContext(connection) as helper_cap:
            build_faculty_compensation_dashboard_context(self.director)
        self.assertLessEqual(len(helper_cap), FACULTY_DASHBOARD_QUERY_BUDGET + 20)

        for i in range(40):
            fac = self._faculty(f"ORM Big {i}", f"91200000{i:02d}")
            self._approved(fac, "50", (i % 27) + 1)
        with CaptureQueriesContext(connection) as big_cap:
            build_faculty_compensation_dashboard_context(self.director)
        self.assertLessEqual(len(big_cap), len(helper_cap) + 15)


class FacultyCompensationDashboardDrilldownTests(FacultyCompensationDashboardB6Base):
    def test_card_urls_resolve(self):
        fac = self._faculty("Drill Fac", "9100000050")
        self._approved(fac, "250", 1)
        ctx = build_faculty_compensation_dashboard_context(self.director)
        self.client.force_login(self.director)
        for card in ctx["faculty_comp_financial_cards"] + ctx["faculty_comp_action_centre"]:
            resp = self.client.get(card["url"])
            self.assertIn(resp.status_code, (200, 302), msg=card["key"])
        self.assertIn("period=THIS_MONTH", self._cards(ctx)["fc_approved_month"]["url"])
        self.assertIn("PENDING_APPROVAL", self._cards(ctx)["fc_pending_approval"]["url"])
        self.assertIn("settlement_status=UNPAID", self._cards(ctx)["fc_unpaid_count"]["url"])
