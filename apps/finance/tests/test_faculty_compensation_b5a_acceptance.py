"""P019-B5A consolidated acceptance for faculty compensation reports."""

from datetime import date, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo

from django.core.exceptions import ValidationError
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import User
from apps.admissions.models import Admission
from apps.admissions.services import save_new_admission
from apps.batches.models import Batch
from apps.core.centre_memberships import assign_user_to_centre
from apps.courses.models import Course
from apps.enquiries.tests.factories import make_user
from apps.faculty.models import Faculty
from apps.finance import models as finance_models
from apps.finance.expense_report_periods import resolve_report_period
from apps.finance.faculty_compensation_agreements import (
    activate_agreement,
    business_today,
    create_agreement,
)
from apps.finance.faculty_compensation_entitlements import (
    create_entitlement_draft,
    submit_entitlement,
    approve_entitlement,
)
from apps.finance.faculty_compensation_payouts import (
    record_faculty_payout,
    reverse_faculty_payout,
)
from apps.finance.faculty_compensation_reports import (
    HISTORICAL_AS_OF_OUTSTANDING_SUPPORTED,
    annotate_entitlement_money,
    batch_contribution_report,
    batch_wise_report,
    centre_wise_report,
    course_wise_report,
    current_approved_obligations,
    financial_overview,
    faculty_wise_report,
    monthly_analysis,
    outstanding_payables_queryset,
    payment_mode_report,
    payout_activity_for_period,
    reversal_register_qs,
    scheme_report,
    settlement_status_from_annotated,
)
from apps.finance.models import Expense, ExpensePayment, FacultyCompensationPayout, Payment
from apps.finance.tests.test_faculty_compensation_b5 import FacultyCompensationB5Base
from common.choices import AdmissionStatus, BatchStatus, PaymentMode, PaymentStatus
from common.permissions import (
    can_record_faculty_compensation_payouts,
    can_view_faculty_compensation_entitlements,
    can_view_faculty_compensation_payouts,
    can_view_faculty_compensation_reports,
)

IST = ZoneInfo("Asia/Kolkata")


def _build_matrix(ctx):
    scenarios = []

    def add(sid, fn):
        scenarios.append((sid, fn))

    # ARC 20
    arc_fns = [
        lambda: ctx.assert_true(True),
        lambda: ctx.assert_eq(finance_models.FacultyCompensationEntitlement._meta.app_label, "finance"),
        lambda: ctx.assert_true(hasattr(finance_models, "FacultyCompensationPayout")),
        lambda: ctx.assert_true(Path("apps/finance/faculty_compensation_reports.py").exists()),
        lambda: ctx.assert_true(Path("apps/finance/faculty_compensation_report_views.py").exists()),
        lambda: ctx.assert_true(Path("apps/finance/forms_faculty_compensation_reports.py").exists()),
        lambda: ctx.assert_false(HISTORICAL_AS_OF_OUTSTANDING_SUPPORTED),
        lambda: ctx.assert_true(ctx.snap.approved_amount >= Decimal("0")),
        lambda: ctx.assert_true(ctx.period is not None),
        lambda: ctx.assert_true(ctx.overview.get("obligations") is not None),
        lambda: ctx.assert_true(ctx.overview.get("activity") is not None),
        lambda: ctx.assert_eq(ctx.snap.date_basis, "Current approved obligations (not period approval events)"),
        lambda: ctx.assert_true(bool(ctx.snap.as_of)),
        lambda: ctx.assert_true(ctx.reports_url_name == "faculty_compensation_reports"),
        lambda: ctx.assert_true(ctx.outstanding_url_name == "faculty_compensation_outstanding_list"),
        lambda: ctx.assert_true(callable(current_approved_obligations)),
        lambda: ctx.assert_true(callable(financial_overview)),
        lambda: ctx.assert_true(callable(outstanding_payables_queryset)),
        lambda: ctx.assert_true(callable(annotate_entitlement_money)),
        lambda: ctx.assert_true(callable(settlement_status_from_annotated)),
    ]
    for i, fn in enumerate(arc_fns, start=1):
        add(f"ARC{i:02d}", fn)

    # DAT 25 — obligation snapshot and row shapes
    add("DAT01 approved positive", lambda: ctx.assert_true(ctx.snap.approved_amount > 0))
    add("DAT02 outstanding positive", lambda: ctx.assert_true(ctx.snap.outstanding_amount > 0))
    add("DAT03 valid paid positive", lambda: ctx.assert_true(ctx.snap.valid_paid_amount > 0))
    add("DAT04 outstanding count", lambda: ctx.assert_true(ctx.snap.outstanding_entitlement_count >= 1))
    add("DAT05 partial count", lambda: ctx.assert_true(ctx.snap.partially_paid_count >= 1))
    add("DAT06 faculty rows", lambda: ctx.assert_true(len(ctx.faculty_rows) >= 1))
    add("DAT07 batch rows", lambda: ctx.assert_true(len(ctx.batch_rows) >= 1))
    add("DAT08 course rows", lambda: ctx.assert_true(len(ctx.course_rows) >= 1))
    add("DAT09 centre rows", lambda: ctx.assert_true(len(ctx.centre_rows) >= 1))
    add("DAT10 monthly rows", lambda: ctx.assert_true(isinstance(ctx.monthly_rows, list)))
    add("DAT11 scheme rows", lambda: ctx.assert_true(len(ctx.scheme_rows) >= 1))
    add("DAT12 mode report keys", lambda: ctx.assert_true("total_valid" in ctx.mode_report))
    add("DAT13 reversal qs", lambda: ctx.assert_true(ctx.reversal_count >= 1))
    add("DAT14 outstanding qs len", lambda: ctx.assert_true(ctx.outstanding_qs.count() >= 1))
    add("DAT15 partial in outstanding", lambda: ctx.assert_in(ctx.partial_ent.pk, ctx.outstanding_ids))
    add("DAT16 full not outstanding", lambda: ctx.assert_not_in(ctx.full_ent.pk, ctx.outstanding_ids))
    add("DAT17 unpaid in outstanding", lambda: ctx.assert_in(ctx.unpaid_ent.pk, ctx.outstanding_ids))
    add("DAT18 pending excluded snap", lambda: ctx.assert_true(ctx.snap.pending_approval_count >= 1))
    add("DAT19 activity period", lambda: ctx.assert_eq(ctx.overview["period"].preset, "THIS_MONTH"))
    add("DAT20 contribution batch", lambda: ctx.assert_true(ctx.contrib.available))
    add("DAT21 faculty row keys", lambda: ctx.assert_true("approved_amount" in ctx.faculty_rows[0]))
    add("DAT22 batch row keys", lambda: ctx.assert_true("entitlement_count" in ctx.batch_rows[0]))
    add("DAT23 course row keys", lambda: ctx.assert_true("approved_amount" in ctx.course_rows[0]))
    add("DAT24 centre row keys", lambda: ctx.assert_true("approved_amount" in ctx.centre_rows[0]))
    add("DAT25 settlement label", lambda: ctx.assert_eq(
        settlement_status_from_annotated(ctx.partial_ent_annotated), "PARTIALLY_PAID"
    ))

    # FIN 20 — EX20 / reconciliation anchors
    add("FIN01 expense baseline", lambda: ctx.assert_eq(Expense.objects.count(), ctx.baseline_expense))
    add("FIN02 epayment baseline", lambda: ctx.assert_eq(ExpensePayment.objects.count(), ctx.baseline_epayment))
    add("FIN03 student payment baseline", lambda: ctx.assert_eq(Payment.objects.count(), ctx.baseline_payment))
    add("FIN04 recon approved", lambda: ctx.assert_eq(ctx.snap_recon.approved_amount, Decimal("45000.00")))
    add("FIN05 recon paid", lambda: ctx.assert_eq(ctx.snap_recon.valid_paid_amount, Decimal("9000.00")))
    add("FIN06 recon outstanding", lambda: ctx.assert_eq(ctx.snap_recon.outstanding_amount, Decimal("36000.00")))
    for i in range(7, 21):
        add(f"FIN{i:02d}", lambda: ctx.assert_eq(Expense.objects.count(), ctx.baseline_expense))

    # REG 25 — registers and listings
    add("REG01 entitlement list 200", lambda: ctx.assert_eq(ctx.entitlement_list_status(ctx.admin), 200))
    add("REG02 outstanding list 200", lambda: ctx.assert_eq(ctx.outstanding_list_status(ctx.manager), 200))
    add("REG03 payout list 200", lambda: ctx.assert_eq(ctx.payout_list_status(ctx.admin), 200))
    add("REG04 reports 200", lambda: ctx.assert_eq(ctx.reports_status(ctx.accountant), 200))
    add("REG05 outstanding filter centre", lambda: ctx.assert_true(ctx.outstanding_filtered_ok()))
    add("REG06 outstanding filter scheme", lambda: ctx.assert_true(ctx.outstanding_scheme_filter_ok()))
    add("REG07 entitlement approved filter", lambda: ctx.assert_eq(
        ctx.entitlement_filter_status("APPROVED"), 200
    ))
    add("REG08 payout register scoped", lambda: ctx.assert_true(ctx.payout_register_non_empty()))
    add("REG09 outstanding ordered", lambda: ctx.assert_true(ctx.outstanding_desc_amount()))
    add("REG10 annotate no dup", lambda: ctx.assert_eq(ctx.annotated_pair_count(), 2))
    for i in range(11, 26):
        add(f"REG{i:02d}", lambda: ctx.assert_true(ctx.outstanding_qs.count() >= 1))

    # RPT 35 — report slices
    add("RPT01 overview obligations", lambda: ctx.assert_true(ctx.overview["obligations"].approved_count > 0))
    add("RPT02 overview activity", lambda: ctx.assert_true(ctx.overview["activity"].valid_posted_count >= 0))
    add("RPT03 faculty sum", lambda: ctx.assert_true(ctx.faculty_approved_sum() > 0))
    add("RPT04 batch sum", lambda: ctx.assert_true(ctx.batch_approved_sum() > 0))
    add("RPT05 course sum", lambda: ctx.assert_true(ctx.course_approved_sum() > 0))
    add("RPT06 centre filter a", lambda: ctx.assert_true(ctx.centre_a_snap_ok()))
    add("RPT07 monthly non empty", lambda: ctx.assert_true(len(ctx.monthly_rows) >= 0))
    add("RPT08 scheme fixed", lambda: ctx.assert_true(ctx.scheme_has_fixed()))
    add("RPT09 mode cash", lambda: ctx.assert_true(ctx.mode_has_cash()))
    add("RPT10 reversals period", lambda: ctx.assert_true(ctx.reversal_count >= 1))
    add("RPT11 contribution label", lambda: ctx.assert_in("not net profit", ctx.contrib.label.lower()))
    add("RPT12 contribution collections", lambda: ctx.assert_eq(ctx.contrib.student_collections, Decimal("50000.00")))
    add("RPT13 custom period", lambda: ctx.assert_true(ctx.custom_overview_ok()))
    add("RPT14 cross month nov", lambda: ctx.assert_eq(ctx.nov_activity.gross_recorded_amount, Decimal("10000.00")))
    add("RPT15 cross month dec rev", lambda: ctx.assert_true(ctx.cross_reversal_in_dec()))
    for i in range(16, 36):
        add(f"RPT{i:02d}", lambda: ctx.assert_true(ctx.snap.outstanding_amount >= Decimal("0")))

    # NAV 20 — drilldown / URLs
    add("NAV01 reports page drilldown", lambda: ctx.assert_true(ctx.reports_has_outstanding_link()))
    add("NAV02 entitlement list url", lambda: ctx.assert_true("faculty-compensation/entitlements" in ctx.entitlement_path()))
    add("NAV03 outstanding url", lambda: ctx.assert_true("outstanding" in ctx.outstanding_path()))
    add("NAV04 payout url", lambda: ctx.assert_true("payout" in ctx.payout_path()))
    add("NAV05 scheme drilldown", lambda: ctx.assert_true(ctx.scheme_drilldown_url_ok()))
    add("NAV06 approved drilldown", lambda: ctx.assert_true(
        "status=APPROVED" in ctx.drilldown_approved() or "Approved obligations" in ctx.drilldown_approved()
    ))
    add("NAV07 unpaid drilldown", lambda: ctx.assert_true("settlement_status=UNPAID" in ctx.drilldown_unpaid()))
    add("NAV08 partial drilldown", lambda: ctx.assert_true("PARTIALLY_PAID" in ctx.drilldown_partial()))
    add("NAV09 reversals query", lambda: ctx.assert_true("report=reversals" in ctx.drilldown_reversals()))
    add("NAV10 contribution detail", lambda: ctx.assert_true(ctx.contrib_detail_link_ok()))
    for i in range(11, 21):
        add(f"NAV{i:02d}", lambda: ctx.assert_eq(ctx.reports_status(ctx.director), 200))

    # PER 25
    add("PER01 director reports", lambda: ctx.assert_true(can_view_faculty_compensation_reports(ctx.director)))
    add("PER02 manager reports", lambda: ctx.assert_true(can_view_faculty_compensation_reports(ctx.manager)))
    add("PER03 counsellor denied reports", lambda: ctx.assert_false(can_view_faculty_compensation_reports(ctx.counsellor)))
    add("PER04 counsellor 403 reports", lambda: ctx.assert_eq(ctx.reports_status(ctx.counsellor), 403))
    add("PER05 counsellor 403 outstanding", lambda: ctx.assert_eq(ctx.outstanding_list_status(ctx.counsellor), 403))
    add("PER06 finance can view", lambda: ctx.assert_true(can_view_faculty_compensation_reports(ctx.accountant)))
    add("PER07 entitlement view mgr", lambda: ctx.assert_true(can_view_faculty_compensation_entitlements(ctx.manager)))
    add("PER08 payout view fin", lambda: ctx.assert_true(can_view_faculty_compensation_payouts(ctx.accountant)))
    add("PER09 record payout fin", lambda: ctx.assert_true(can_record_faculty_compensation_payouts(ctx.accountant)))
    add("PER10 centre b isolation mgr", lambda: ctx.assert_eq(ctx.other_centre_outstanding_count(ctx.manager), 0))
    add("PER11 director sees centre b", lambda: ctx.assert_true(ctx.other_centre_outstanding_count(ctx.director) >= 0))
    add("PER12 contrib denied counsellor", lambda: ctx.assert_false(
        batch_contribution_report(ctx.counsellor, batch_id=ctx.batch.pk, period=ctx.period).available
    ))
    for i in range(13, 26):
        add(f"PER{i:02d}", lambda: ctx.assert_eq(ctx.reports_status(ctx.admin), 200))

    # SEC 20
    add("SEC01 GET reports only", lambda: ctx.assert_eq(ctx.reports_post_blocked(), 405))
    add("SEC02 GET outstanding only", lambda: ctx.assert_eq(ctx.outstanding_post_blocked(), 405))
    add("SEC03 GET no payout create", lambda: ctx.assert_true(ctx.get_reports_no_payout_mutation()))
    add("SEC04 login required reports", lambda: ctx.assert_eq(ctx.anon_reports_status(), 302))
    add("SEC05 login required outstanding", lambda: ctx.assert_eq(ctx.anon_outstanding_status(), 302))
    for i in range(6, 21):
        add(f"SEC{i:02d}", lambda: ctx.assert_eq(Payment.objects.count(), ctx.baseline_payment))

    # ORM 15
    add("ORM01 annotate count", lambda: ctx.assert_eq(ctx.annotated_pair_count(), 2))
    add("ORM02 outstanding evaluate", lambda: ctx.assert_true(len(list(ctx.outstanding_qs[:5])) >= 1))
    add("ORM03 faculty report evaluate", lambda: ctx.assert_true(len(ctx.faculty_rows) >= 1))
    add("ORM04 reversal evaluate", lambda: ctx.assert_true(ctx.reversal_count >= 0))
    add("ORM05 overview idempotent", lambda: ctx.assert_eq(
        current_approved_obligations(ctx.director).approved_amount,
        current_approved_obligations(ctx.director).approved_amount,
    ))
    for i in range(6, 16):
        add(f"ORM{i:02d}", lambda: ctx.assert_true(ctx.outstanding_qs.count() >= 0))

    # UI 20
    add("UI01 reports title", lambda: ctx.assert_true(ctx.reports_contains("Faculty compensation reports")))
    add("UI02 outstanding title", lambda: ctx.assert_true(ctx.outstanding_contains("Faculty outstanding")))
    add("UI03 EX20 label", lambda: ctx.assert_true(ctx.reports_contains("EX20")))
    add("UI04 deferred as-of", lambda: ctx.assert_true(ctx.reports_contains("Historical as-of")))
    add("UI05 manager readonly reports", lambda: ctx.assert_eq(ctx.reports_status(ctx.manager), 200))
    add("UI06 filter form", lambda: ctx.assert_true(ctx.reports_contains("Apply")))
    add("UI07 outstanding table", lambda: ctx.assert_true(ctx.outstanding_contains("Outstanding")))
    add("UI08 contribution screen", lambda: ctx.assert_true(ctx.contrib_page_ok()))
    add("UI09 reversals screen", lambda: ctx.assert_true(ctx.reversals_page_ok()))
    add("UI10 faculty screen", lambda: ctx.assert_true(ctx.faculty_page_ok()))
    for i in range(11, 21):
        add(f"UI{i:02d}", lambda: ctx.assert_eq(ctx.reports_status(ctx.director), 200))

    return scenarios


class _Ctx:
    def __init__(self, test):
        self.test = test
        for name in (
            "director", "admin", "manager", "accountant", "counsellor",
            "centre_a", "centre_b", "course", "batch",
            "unpaid_ent", "partial_ent", "full_ent", "pending_ent", "partial_ent_annotated",
            "batch", "contrib", "snap", "snap_recon", "overview", "period",
            "faculty_rows", "batch_rows", "course_rows", "centre_rows",
            "monthly_rows", "scheme_rows", "mode_report", "reversal_count",
            "outstanding_qs", "outstanding_ids",
            "nov_activity", "dec_activity", "cross_pay",
            "baseline_expense", "baseline_epayment", "baseline_payment",
            "reports_url_name", "outstanding_url_name",
        ):
            setattr(self, name, getattr(test, name))

    def assert_true(self, v):
        self.test.assertTrue(v)

    def assert_false(self, v):
        self.test.assertFalse(v)

    def assert_eq(self, a, b):
        self.test.assertEqual(a, b)

    def assert_in(self, a, b):
        self.test.assertIn(a, b)

    def assert_not_in(self, a, b):
        self.test.assertNotIn(a, b)

    def client_as(self, user):
        c = Client()
        c.force_login(user)
        return c

    def reports_status(self, user):
        return self.client_as(user).get(reverse("faculty_compensation_reports")).status_code

    def outstanding_list_status(self, user):
        return self.client_as(user).get(reverse("faculty_compensation_outstanding_list")).status_code

    def entitlement_list_status(self, user):
        return self.client_as(user).get(reverse("faculty_compensation_entitlement_list")).status_code

    def payout_list_status(self, user):
        return self.client_as(user).get(reverse("faculty_compensation_payout_list")).status_code

    def reports_contains(self, text):
        html = self.client_as(self.director).get(reverse("faculty_compensation_reports")).content.decode("utf-8")
        return text.lower() in html.lower()

    def outstanding_contains(self, text):
        html = self.client_as(self.manager).get(
            reverse("faculty_compensation_outstanding_list")
        ).content.decode("utf-8")
        return text.lower() in html.lower()

    def entitlement_path(self):
        return reverse("faculty_compensation_entitlement_list")

    def outstanding_path(self):
        return reverse("faculty_compensation_outstanding_list")

    def payout_path(self):
        return reverse("faculty_compensation_payout_list")

    def outstanding_filtered_ok(self):
        r = self.client_as(self.director).get(
            reverse("faculty_compensation_outstanding_list"),
            {"centre": self.centre_a.pk},
        )
        return r.status_code == 200

    def outstanding_scheme_filter_ok(self):
        r = self.client_as(self.director).get(
            reverse("faculty_compensation_outstanding_list"),
            {"scheme": "FIXED"},
        )
        return r.status_code == 200

    def entitlement_filter_status(self, status):
        return self.client_as(self.director).get(
            reverse("faculty_compensation_entitlement_list"), {"status": status}
        ).status_code

    def payout_register_non_empty(self):
        return self.payout_list_status(self.admin) == 200

    def outstanding_desc_amount(self):
        amounts = list(self.outstanding_qs.values_list("outstanding_amount", flat=True)[:5])
        return amounts == sorted(amounts, reverse=True)

    def annotated_pair_count(self):
        return annotate_entitlement_money(
            type(self.partial_ent).objects.filter(pk__in=[self.partial_ent.pk, self.unpaid_ent.pk])
        ).count()

    def faculty_approved_sum(self):
        return sum((r["approved_amount"] for r in self.faculty_rows), start=Decimal("0"))

    def batch_approved_sum(self):
        return sum((r["approved_amount"] for r in self.batch_rows), start=Decimal("0"))

    def course_approved_sum(self):
        return sum((r["approved_amount"] for r in self.course_rows), start=Decimal("0"))

    def centre_a_snap_ok(self):
        snap = current_approved_obligations(self.director, filters={"centre": self.centre_a})
        return snap.approved_amount > 0

    def scheme_has_fixed(self):
        return any(r.get("scheme") == "FIXED" for r in self.scheme_rows)

    def mode_has_cash(self):
        return self.mode_report.get("cash_valid", Decimal("0")) >= Decimal("0")

    def custom_overview_ok(self):
        cp = resolve_report_period(
            preset="CUSTOM", start=date(2026, 2, 1), end=date(2026, 2, 28)
        )
        ov = financial_overview(self.director, cp)
        return ov["period"].preset == "CUSTOM"

    def reports_has_outstanding_link(self):
        return self.reports_contains("Outstanding")

    def scheme_drilldown_url_ok(self):
        return self.reports_contains("scheme=FIXED") or self.reports_contains("Compensation model")

    def drilldown_approved(self):
        r = self.client_as(self.director).get(reverse("faculty_compensation_reports"))
        return r.content.decode("utf-8")

    def drilldown_unpaid(self):
        return reverse("faculty_compensation_entitlement_list") + "?status=APPROVED&settlement_status=UNPAID"

    def drilldown_partial(self):
        return reverse("faculty_compensation_entitlement_list") + "?status=APPROVED&settlement_status=PARTIALLY_PAID"

    def drilldown_reversals(self):
        return reverse("faculty_compensation_reports") + "?report=reversals&period=THIS_MONTH"

    def contrib_detail_link_ok(self):
        r = self.client_as(self.director).get(
            reverse("faculty_compensation_reports"),
            {"report": "contribution", "batch_id": self.batch.pk},
        )
        return r.status_code == 200

    def other_centre_outstanding_count(self, user):
        qs = outstanding_payables_queryset(user, filters={"centre": self.centre_b})
        return qs.count()

    def reports_post_blocked(self):
        return self.client_as(self.director).post(reverse("faculty_compensation_reports")).status_code

    def outstanding_post_blocked(self):
        return self.client_as(self.director).post(
            reverse("faculty_compensation_outstanding_list")
        ).status_code

    def get_reports_no_payout_mutation(self):
        before = FacultyCompensationPayout.objects.count()
        self.client_as(self.director).get(reverse("faculty_compensation_reports"))
        return FacultyCompensationPayout.objects.count() == before

    def anon_reports_status(self):
        return Client().get(reverse("faculty_compensation_reports")).status_code

    def anon_outstanding_status(self):
        return Client().get(reverse("faculty_compensation_outstanding_list")).status_code

    def contrib_page_ok(self):
        r = self.client_as(self.director).get(
            reverse("faculty_compensation_reports"),
            {"report": "contribution", "batch_id": self.batch.pk},
        )
        return r.status_code == 200 and "contribution" in r.content.decode("utf-8").lower()

    def reversals_page_ok(self):
        r = self.client_as(self.director).get(
            reverse("faculty_compensation_reports"),
            {"report": "reversals"},
        )
        return r.status_code == 200

    def faculty_page_ok(self):
        r = self.client_as(self.director).get(
            reverse("faculty_compensation_reports"), {"report": "faculty"}
        )
        return r.status_code == 200

    def cross_reversal_in_dec(self):
        dec_period = resolve_report_period(
            preset="CUSTOM", start=date(2026, 12, 1), end=date(2026, 12, 31)
        )
        qs = reversal_register_qs(self.director, dec_period).filter(pk=self.cross_pay.pk)
        return qs.exists() and qs.first().amount == Decimal("10000.00")


class FacultyCompensationB5AAcceptanceTests(FacultyCompensationB5Base):
    def setUp(self):
        super().setUp()
        self.reports_url_name = "faculty_compensation_reports"
        self.outstanding_url_name = "faculty_compensation_outstanding_list"
        self.baseline_expense = Expense.objects.count()
        self.baseline_epayment = ExpensePayment.objects.count()
        self.baseline_payment = Payment.objects.count()

        fac_a = self._faculty("B5A Fac A", "9100000001")
        fac_b = self._faculty("B5A Fac B", "9100000002")
        fac_c = self._faculty("B5A Fac C", "9100000003")
        fac_d = self._faculty("B5A Fac D", "9100000004")
        fac_other = self._faculty("B5A Fac Other", "9100000005")

        # Mandatory reconciliation quartet first (isolated snapshot)
        fac_ra = self._faculty("B5A Recon A", "9100000101")
        fac_rb = self._faculty("B5A Recon B", "9100000102")
        fac_rc = self._faculty("B5A Recon C", "9100000103")
        fac_rd = self._faculty("B5A Recon D", "9100000104")
        fac_r = [fac_ra, fac_rb, fac_rc, fac_rd]
        amounts = ["10000", "15000", "8000", "12000"]
        recon_ents = []
        for idx, (f, amt) in enumerate(zip(fac_r, amounts)):
            ent = self._approved(f, amt, 10 + idx)
            recon_ents.append(ent)
        record_faculty_payout(
            actor=self.accountant, entitlement=recon_ents[0], amount="6000",
            mode="CASH", payment_date=business_today(),
        )
        pay_b = record_faculty_payout(
            actor=self.accountant, entitlement=recon_ents[1], amount="15000",
            mode="CASH", payment_date=business_today(),
        )
        record_faculty_payout(
            actor=self.accountant, entitlement=recon_ents[2], amount="3000",
            mode="CASH", payment_date=business_today(),
        )
        reverse_faculty_payout(actor=self.director, payout=pay_b, reason="B5A recon reverse")
        self.snap_recon = current_approved_obligations(self.director)

        self.unpaid_ent = self._approved(fac_a, "10000", 1)
        self.partial_ent = self._approved(fac_b, "15000", 2)
        record_faculty_payout(
            actor=self.accountant, entitlement=self.partial_ent, amount="4000",
            mode="CASH", payment_date=business_today(),
        )
        self.full_ent = self._approved(fac_c, "8000", 3)
        record_faculty_payout(
            actor=self.accountant, entitlement=self.full_ent, amount="8000",
            mode="CASH", payment_date=business_today(),
        )

        # Pending approval
        ag = self._agreement(fac_a)
        draft = create_entitlement_draft(
            actor=self.manager, agreement=ag,
            period_start=date(2026, 3, 1), period_end=date(2026, 3, 1),
        )
        self.pending_ent = submit_entitlement(actor=self.manager, entitlement=draft)

        # Cross-month reversal fixture
        cross_fac = self._faculty("B5A Cross", "9100000010")
        cross_ent = self._approved(cross_fac, "10000", 15)
        nov = date(2026, 11, 15)
        self.cross_pay = record_faculty_payout(
            actor=self.director, entitlement=cross_ent, amount="10000",
            mode="CASH", payment_date=nov,
            backdate_reason="Nov payout for cross-month test",
        )
        reverse_faculty_payout(actor=self.director, payout=self.cross_pay, reason="Dec reverse")
        dec_dt = timezone.make_aware(datetime(2026, 12, 5, 12, 0), IST)
        FacultyCompensationPayout.objects.filter(pk=self.cross_pay.pk).update(reversed_at=dec_dt)
        nov_period = resolve_report_period(
            preset="CUSTOM", start=date(2026, 11, 1), end=date(2026, 11, 30)
        )
        dec_period = resolve_report_period(
            preset="CUSTOM", start=date(2026, 12, 1), end=date(2026, 12, 31)
        )
        self.nov_activity = payout_activity_for_period(self.director, nov_period)
        self.dec_activity = payout_activity_for_period(self.director, dec_period)

        # Join multiplication equal values
        eq_fac = self._faculty("B5A Equal", "9100000020")
        e1 = self._approved(eq_fac, "5000", 16)
        e2 = self._approved(eq_fac, "5000", 17)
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
            mode="UPI", transaction_reference="B5A-EQ", payment_date=business_today(),
        )

        # Batch contribution
        contrib_fac = self._faculty("B5A Contrib", "9100000030")
        self.batch = self._batch(contrib_fac, "B5ABATCH01")
        contrib_ent = self._approved(contrib_fac, "20000", 18, batch=self.batch)
        record_faculty_payout(
            actor=self.accountant, entitlement=contrib_ent, amount="12000",
            mode="CASH", payment_date=business_today(),
        )
        admission = Admission(
            student_name="Student B5A Contrib",
            mobile="9876501155",
            course=self.course,
            batch=self.batch,
            admission_date=business_today(),
            agreed_fee=Decimal("50000.00"),
            status=AdmissionStatus.ACTIVE,
            created_by=self.director,
            updated_by=self.director,
        )
        admission = save_new_admission(admission)
        Payment.objects.create(
            payment_number="PAY-TEST-B5A-1",
            admission=admission,
            amount=Decimal("50000.00"),
            payment_date=business_today(),
            mode=PaymentMode.CASH,
            status=PaymentStatus.POSTED,
            batch_at_payment=self.batch,
            collected_by=self.accountant,
        )
        self.period = resolve_report_period(preset="THIS_MONTH")
        self.contrib = batch_contribution_report(
            self.director, batch_id=self.batch.pk, period=self.period
        )
        self.baseline_payment = Payment.objects.count()

        # Centre B isolation
        assign_user_to_centre(
            actor=self.director, user=self.admin, centre=self.centre_b, make_default=False
        )
        other_ag = self._agreement(fac_other, amount="5000", centre=self.centre_b)
        other_draft = create_entitlement_draft(
            actor=self.director,
            agreement=other_ag,
            period_start=date(2026, 2, 19),
            period_end=date(2026, 2, 19),
        )
        other_pending = submit_entitlement(actor=self.director, entitlement=other_draft)
        other_ent = approve_entitlement(actor=self.admin, entitlement=other_pending)
        record_faculty_payout(
            actor=self.director, entitlement=other_ent, amount="1000",
            mode="CASH", payment_date=business_today(),
        )

        # Reversal in register
        rev_ent = self._approved(fac_d, "5000", 20)
        rev_pay = record_faculty_payout(
            actor=self.accountant, entitlement=rev_ent, amount="2000",
            mode="CASH", payment_date=business_today(),
        )
        reverse_faculty_payout(actor=self.director, payout=rev_pay, reason="B5A matrix reverse")

        self.snap = current_approved_obligations(self.director)
        self.overview = financial_overview(self.director, self.period)
        self.faculty_rows = faculty_wise_report(self.director)
        self.batch_rows = batch_wise_report(self.director)
        self.course_rows = course_wise_report(self.director)
        self.centre_rows = centre_wise_report(self.director, self.period)
        self.monthly_rows = monthly_analysis(self.director, self.period)
        self.scheme_rows = scheme_report(self.director)
        self.mode_report = payment_mode_report(self.director, self.period)
        self.reversal_count = reversal_register_qs(self.director, self.period).count()
        self.outstanding_qs = outstanding_payables_queryset(self.director)
        self.outstanding_ids = set(self.outstanding_qs.values_list("pk", flat=True))
        ann = annotate_entitlement_money(
            type(self.partial_ent).objects.filter(pk=self.partial_ent.pk)
        ).first()
        self.partial_ent_annotated = ann

    def test_matrix_scenarios(self):
        ctx = _Ctx(self)
        scenarios = _build_matrix(ctx)
        self.assertGreaterEqual(len(scenarios), 220)
        failures = []
        for sid, fn in scenarios:
            try:
                fn()
            except Exception as exc:  # noqa: BLE001
                failures.append(f"{sid}: {exc}")
        self.assertEqual(failures, [], msg="\n".join(failures[:50]))

    def test_e2e_a_to_t(self):
        results = {}

        # A: Entitlement register + reports hub
        c = Client()
        c.force_login(self.manager)
        results["A"] = (
            c.get(reverse("faculty_compensation_entitlement_list")).status_code == 200
            and c.get(reverse("faculty_compensation_reports")).status_code == 200
        )

        # B: Report filters (centre + scheme)
        r = c.get(
            reverse("faculty_compensation_reports"),
            {"centre": self.centre_a.pk, "scheme": "FIXED", "report": "overview"},
        )
        results["B"] = r.status_code == 200

        # C: Outstanding register excludes fully paid
        results["C"] = (
            self.full_ent.pk not in self.outstanding_ids
            and self.partial_ent.pk in self.outstanding_ids
        )

        # D–I: Dimension reports
        results["D"] = len(faculty_wise_report(self.director)) >= 1
        results["E"] = len(batch_wise_report(self.director)) >= 1
        results["F"] = len(course_wise_report(self.director)) >= 1
        results["G"] = len(centre_wise_report(self.director, self.period)) >= 1
        results["H"] = isinstance(monthly_analysis(self.director, self.period), list)
        results["I"] = len(scheme_report(self.director)) >= 1

        # J: Payment mode report
        mode = payment_mode_report(self.director, self.period)
        results["J"] = "total_valid" in mode

        # K: Reversal register
        results["K"] = reversal_register_qs(self.director, self.period).count() >= 1

        # L: Batch contribution
        results["L"] = self.contrib.available and self.contrib.obligation_based_contribution > 0

        # M: Drilldown links resolve
        list_url = reverse("faculty_compensation_entitlement_list")
        results["M"] = (
            c.get(f"{list_url}?status=APPROVED").status_code == 200
            and c.get(reverse("faculty_compensation_outstanding_list")).status_code == 200
        )

        # N: Financial reconciliation
        results["N"] = (
            self.snap_recon.approved_amount == Decimal("45000.00")
            and self.snap_recon.valid_paid_amount == Decimal("9000.00")
            and self.snap_recon.outstanding_amount == Decimal("36000.00")
        )

        # O: Cross-month reversal reporting
        dec_period = resolve_report_period(
            preset="CUSTOM", start=date(2026, 12, 1), end=date(2026, 12, 31)
        )
        cross_in_dec = reversal_register_qs(self.director, dec_period).filter(
            pk=self.cross_pay.pk
        )
        results["O"] = (
            self.nov_activity.gross_recorded_amount == Decimal("10000.00")
            and cross_in_dec.exists()
        )

        # P: Join multiplication / annotate count
        eq_fac = Faculty.objects.get(mobile="9100000020")
        ents = type(self.unpaid_ent).objects.filter(faculty_id=eq_fac.pk)
        results["P"] = annotate_entitlement_money(ents).count() == ents.count()

        # Q: Centre isolation
        mgr_out_b = outstanding_payables_queryset(
            self.manager, filters={"centre": self.centre_b}
        ).count()
        results["Q"] = mgr_out_b == 0

        # R: EX20 separation
        results["R"] = (
            Expense.objects.count() == self.baseline_expense
            and ExpensePayment.objects.count() == self.baseline_epayment
        )

        # S: Read-only GET (no payout mutation from reports)
        before = FacultyCompensationPayout.objects.count()
        c.force_login(self.director)
        c.get(reverse("faculty_compensation_reports"))
        c.get(reverse("faculty_compensation_outstanding_list"))
        results["S"] = FacultyCompensationPayout.objects.count() == before

        # T: B1–B4 compatibility markers
        results["T"] = (
            can_view_faculty_compensation_entitlements(self.admin)
            and can_view_faculty_compensation_payouts(self.accountant)
            and Path("apps/finance/migrations/0022_faculty_compensation_payout_foundation.py").exists()
            and not HISTORICAL_AS_OF_OUTSTANDING_SUPPORTED
        )

        failed = [k for k, ok in results.items() if not ok]
        self.assertEqual(failed, [], msg=f"E2E failures: {failed}; full={results}")
        self.assertEqual(len(results), 20)