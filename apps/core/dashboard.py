"""Operations dashboard data assembly.

Enquiry, batch, and admission metrics use live queries. Finance collections
and Latest Admissions payment status use P015-B2 payment services when the
viewer is authorized. Fee Dues overview metrics reuse accepted P017 helpers
via ``dashboard_fee_dues`` (P017-B4 / DB01–DB12). Expense overview reuses
P018-B6 reporting helpers via ``expense_dashboard`` (P018-B7 / DE01–DE25).
Faculty Compensation overview reuses P019-B5 helpers via
``faculty_compensation_dashboard`` (P019-B6 / FD01–FD25).
"""

from django.db.models import Count, Q
from django.urls import reverse

from apps.admissions.models import Admission
from apps.batches.models import Batch
from apps.core.dashboard_fee_dues import build_fee_dues_dashboard_context
from apps.enquiries.models import Enquiry
from apps.finance.expense_dashboard import build_expense_dashboard_context
from apps.finance.faculty_compensation_dashboard import (
    build_faculty_compensation_dashboard_context,
)
from apps.finance.unified_financial_dashboard import (
    build_unified_financial_dashboard_context,
)
from apps.finance.services import (
    annotate_financials,
    collections_reconcile_with_unallocated,
    financial_summary_from_annotation,
    todays_batch_collections,
    todays_batch_reversal_adjustments,
    todays_collection_summary,
    todays_net_recorded_activity,
    todays_unallocated_collections,
    todays_unallocated_reversal_adjustments,
)
from common.choices import AdmissionStatus, BatchStatus, EnquiryStatus
from common.permissions import (
    can_view_admissions,
    can_view_batches,
    can_view_dashboard_finance,
    can_view_enquiries,
)

DASHBOARD_LIST_LIMIT = 10


def build_dashboard_context(
    user=None,
    *,
    uf_period: str | None = None,
    uf_start: str | None = None,
    uf_end: str | None = None,
    uf_centre: str | None = None,
):
    """Return template context for the operations dashboard."""
    # user=None: assembler used by isolated metric tests — load operational
    # KPI sources. Request paths always pass request.user and apply RBAC.
    if user is None:
        show_enquiries = True
        show_admissions = True
        show_batches = True
        show_finance = False
    else:
        show_enquiries = bool(can_view_enquiries(user))
        show_admissions = bool(can_view_admissions(user))
        show_batches = bool(can_view_batches(user))
        show_finance = bool(can_view_dashboard_finance(user))

    if show_enquiries:
        enquiry_stats = Enquiry.objects.aggregate(
            total_enquiries=Count("id"),
            new_enquiries=Count("id", filter=Q(status=EnquiryStatus.NEW)),
        )
        follow_up_qs = Enquiry.objects.overdue_follow_ups()
        follow_up_count = follow_up_qs.count()
        follow_ups = list(follow_up_qs[:DASHBOARD_LIST_LIMIT])
        recent_enquiries = list(
            Enquiry.objects.select_related("course", "assigned_to")
            .order_by("-created_at", "-id")[:DASHBOARD_LIST_LIMIT]
        )
    else:
        enquiry_stats = {"total_enquiries": None, "new_enquiries": None}
        follow_up_count = None
        follow_ups = []
        recent_enquiries = []

    ongoing_batches_count = (
        Batch.objects.filter(status=BatchStatus.ONGOING).count() if show_batches else None
    )
    active_admissions_count = (
        Admission.objects.filter(status=AdmissionStatus.ACTIVE).count()
        if show_admissions
        else None
    )

    if show_admissions:
        latest_qs = (
            Admission.objects.filter(status=AdmissionStatus.ACTIVE)
            .select_related("course", "batch")
            .order_by("-admission_date", "-id")
        )
        if show_finance:
            latest_qs = annotate_financials(latest_qs)
        latest_admissions = list(latest_qs[:DASHBOARD_LIST_LIMIT])
        if show_finance:
            for admission in latest_admissions:
                admission.finance = financial_summary_from_annotation(admission)
    else:
        latest_admissions = []

    finance_summary = None
    batch_collections = []
    unallocated_collections = None
    collections_reconcile = True
    net_recorded = None
    batch_reversal_adjustments = []
    unallocated_reversal_adjustments = None
    reversal_adjustments_reconcile = True
    if show_finance:
        finance_summary = todays_collection_summary()
        batch_collections = todays_batch_collections()
        unallocated_collections = todays_unallocated_collections()
        collections_reconcile = collections_reconcile_with_unallocated(
            summary=finance_summary,
            batch_rows=batch_collections,
            unallocated=unallocated_collections,
        )
        finance_summary["reconciles_with_batches"] = collections_reconcile
        # Gross / adjustments / net are reporting layers — distinct from valid POSTED.
        net_recorded = todays_net_recorded_activity()
        batch_reversal_adjustments = todays_batch_reversal_adjustments()
        unallocated_reversal_adjustments = todays_unallocated_reversal_adjustments()
        reversal_adjustments_reconcile = collections_reconcile_with_unallocated(
            summary=net_recorded["adjustments"],
            batch_rows=batch_reversal_adjustments,
            unallocated=unallocated_reversal_adjustments,
        )

    enquiry_list_url = reverse("enquiry_list")
    followup_list_url = reverse("enquiry_followup_list")
    admission_list_url = reverse("admission_list")
    batch_list_url = reverse("batch_list")
    new_enquiries_url = f"{enquiry_list_url}?status={EnquiryStatus.NEW}"
    due_followups_url = f"{followup_list_url}?category=due"
    ongoing_batches_url = f"{batch_list_url}?status=ongoing"
    active_admissions_url = f"{admission_list_url}?status=active"

    fee_dues = build_fee_dues_dashboard_context(user)
    dues_kpi = fee_dues["dues_follow_ups_kpi"]
    expense_dash = build_expense_dashboard_context(user)
    faculty_comp_dash = build_faculty_compensation_dashboard_context(user)
    unified_dash = build_unified_financial_dashboard_context(
        user,
        period_preset=uf_period,
        custom_start=uf_start,
        custom_end=uf_end,
        centre_raw=uf_centre,
        fee_dues_ctx=fee_dues,
        expense_dash_ctx=expense_dash,
        faculty_comp_dash_ctx=faculty_comp_dash,
    )

    def _kpi(available, value, url, *, reason="", dependency=""):
        return {
            "available": available,
            "value": value if available else None,
            "url": url if available else "",
            "unavailable_reason": "" if available else (reason or "Not authorized"),
            "dependency": dependency,
        }

    admissions_kpi = _kpi(
        show_admissions,
        active_admissions_count,
        active_admissions_url,
        reason="Admissions view not authorized",
        dependency="Admissions",
    )
    enquiries_kpi = _kpi(
        show_enquiries,
        enquiry_stats["total_enquiries"],
        enquiry_list_url,
        reason="Enquiry view not authorized",
        dependency="Enquiries",
    )
    batches_kpi = _kpi(
        show_batches,
        ongoing_batches_count,
        ongoing_batches_url,
        reason="Batch view not authorized",
        dependency="Batches",
    )
    new_enquiries_kpi = _kpi(
        show_enquiries,
        enquiry_stats["new_enquiries"],
        new_enquiries_url,
        reason="Enquiry view not authorized",
        dependency="Enquiries",
    )
    followups_kpi = _kpi(
        show_enquiries,
        follow_up_count,
        due_followups_url,
        reason="Enquiry view not authorized",
        dependency="Enquiries",
    )

    kpis = [
        {
            "key": "total_admissions",
            "title": "Total Admissions",
            "icon": "bi-mortarboard",
            "tone": "info",
            **admissions_kpi,
        },
        {
            "key": "total_enquiries",
            "title": "Total Enquiries",
            "icon": "bi-people",
            "tone": "primary",
            **enquiries_kpi,
        },
        {
            "key": "ongoing_batches",
            "title": "Ongoing Batches",
            "icon": "bi-calendar3",
            "tone": "primary",
            **batches_kpi,
        },
        {
            "key": "new_enquiries",
            "title": "New Enquiries",
            "icon": "bi-person-plus",
            "tone": "success",
            **new_enquiries_kpi,
        },
        {
            "key": "enquiry_follow_ups",
            "title": "Enquiry Follow-ups",
            "icon": "bi-telephone",
            "tone": "warning",
            **followups_kpi,
        },
        {
            "key": "dues_follow_ups",
            "title": "Dues Follow-ups",
            "icon": "bi-wallet2",
            "tone": "danger",
            "available": dues_kpi["available"],
            "value": dues_kpi["value"],
            "url": dues_kpi["url"],
            "unavailable_reason": dues_kpi["unavailable_reason"],
            "dependency": "Finance dues follow-ups",
        },
    ]

    # Query budget: authorized domain queries only + Fee Dues + Expenses.
    query_budget = 2  # fee_dues + expense/fc/unified assemblers always called
    if show_enquiries:
        query_budget += 4
    if show_admissions:
        query_budget += 2
    if show_batches:
        query_budget += 1
    if show_finance:
        query_budget += 7
    if fee_dues["fee_dues_overview_available"]:
        query_budget += 12
    if fee_dues["fee_dues_followup_centre_available"]:
        query_budget += 8
    query_budget += int(expense_dash.get("expense_query_budget_delta") or 0)
    query_budget += int(faculty_comp_dash.get("faculty_comp_query_budget_delta") or 0)
    query_budget += int(unified_dash.get("unified_query_budget_delta") or 0)

    return {
        "page_title": "Operations Dashboard",
        "kpis": kpis,
        "enquiry_follow_ups": follow_ups,
        "enquiry_follow_ups_count": follow_up_count if show_enquiries else 0,
        "enquiry_follow_ups_limit": DASHBOARD_LIST_LIMIT,
        "enquiry_tables_available": show_enquiries,
        "recent_enquiries": recent_enquiries,
        "recent_enquiries_limit": DASHBOARD_LIST_LIMIT,
        "latest_admissions": latest_admissions,
        "latest_admissions_available": show_admissions,
        "latest_admissions_limit": DASHBOARD_LIST_LIMIT,
        "show_admission_payment_status": show_finance and show_admissions,
        "action_centre_available": False,
        "finance_section_available": show_finance,
        "finance_section_unauthorized": bool(user) and not show_finance,
        "finance_summary": finance_summary,
        "batch_collections": batch_collections,
        "unallocated_collections": unallocated_collections,
        "collections_reconcile": collections_reconcile,
        "net_recorded": net_recorded,
        "batch_reversal_adjustments": batch_reversal_adjustments,
        "unallocated_reversal_adjustments": unallocated_reversal_adjustments,
        "reversal_adjustments_reconcile": reversal_adjustments_reconcile,
        "preferred_timings_available": False,
        "admission_list_url": admission_list_url,
        "enquiry_list_url": enquiry_list_url,
        "followup_list_url": followup_list_url,
        "due_followups_url": due_followups_url,
        "dashboard_query_budget": query_budget,
        "fee_dues_overview_available": fee_dues["fee_dues_overview_available"],
        "fee_dues_followup_centre_available": fee_dues[
            "fee_dues_followup_centre_available"
        ],
        "fee_dues_business_date": fee_dues["fee_dues_business_date"],
        "fee_dues_as_of_label": fee_dues["fee_dues_as_of_label"],
        "fee_dues_financial_cards": fee_dues["fee_dues_financial_cards"],
        "fee_dues_distribution": fee_dues["fee_dues_distribution"],
        "fee_dues_action_centre": fee_dues["fee_dues_action_centre"],
        "fee_dues_followup_date_reconcile": fee_dues.get(
            "fee_dues_followup_date_reconcile"
        ),
        "expense_overview_available": expense_dash["expense_overview_available"],
        "expense_action_centre_available": expense_dash[
            "expense_action_centre_available"
        ],
        "expense_as_of": expense_dash["expense_as_of"],
        "expense_as_of_label": expense_dash["expense_as_of_label"],
        "expense_period_label": expense_dash["expense_period_label"],
        "expense_timezone_name": expense_dash["expense_timezone_name"],
        "expense_financial_cards": expense_dash["expense_financial_cards"],
        "expense_action_centre": expense_dash["expense_action_centre"],
        "expense_monthly_trend": expense_dash["expense_monthly_trend"],
        "expense_category_rows": expense_dash["expense_category_rows"],
        "expense_today_payments": expense_dash["expense_today_payments"],
        "expense_today_mode_rows": expense_dash["expense_today_mode_rows"],
        "expense_reversal_month": expense_dash["expense_reversal_month"],
        "expense_recent": expense_dash["expense_recent"],
        "expense_anomaly_count": expense_dash["expense_anomaly_count"],
        "expense_anomaly_hint": expense_dash["expense_anomaly_hint"],
        "expense_historical_balance_limitation": expense_dash[
            "expense_historical_balance_limitation"
        ],
        "expense_reports_url": expense_dash["expense_reports_url"],
        "faculty_comp_overview_available": faculty_comp_dash[
            "faculty_comp_overview_available"
        ],
        "faculty_comp_action_centre_available": faculty_comp_dash[
            "faculty_comp_action_centre_available"
        ],
        "faculty_comp_as_of": faculty_comp_dash["faculty_comp_as_of"],
        "faculty_comp_as_of_label": faculty_comp_dash["faculty_comp_as_of_label"],
        "faculty_comp_period_label": faculty_comp_dash["faculty_comp_period_label"],
        "faculty_comp_timezone_name": faculty_comp_dash["faculty_comp_timezone_name"],
        "faculty_comp_financial_cards": faculty_comp_dash["faculty_comp_financial_cards"],
        "faculty_comp_action_centre": faculty_comp_dash["faculty_comp_action_centre"],
        "faculty_comp_monthly_trend": faculty_comp_dash["faculty_comp_monthly_trend"],
        "faculty_comp_settlement_distribution": faculty_comp_dash[
            "faculty_comp_settlement_distribution"
        ],
        "faculty_comp_reversal_month": faculty_comp_dash["faculty_comp_reversal_month"],
        "faculty_comp_top_faculty": faculty_comp_dash["faculty_comp_top_faculty"],
        "faculty_comp_top_faculty_limit": faculty_comp_dash.get(
            "faculty_comp_top_faculty_limit", 5
        ),
        "faculty_comp_reports_url": faculty_comp_dash["faculty_comp_reports_url"],
        "faculty_comp_outstanding_url": faculty_comp_dash.get(
            "faculty_comp_outstanding_url", ""
        ),
        "faculty_comp_historical_as_of_deferred": faculty_comp_dash[
            "faculty_comp_historical_as_of_deferred"
        ],
        # P020-B5 Unified Financial Overview
        "unified_finance_section_visible": unified_dash["unified_finance_section_visible"],
        "unified_finance_overview_available": unified_dash[
            "unified_finance_overview_available"
        ],
        "unified_period_preset": unified_dash["unified_period_preset"],
        "unified_period_label": unified_dash["unified_period_label"],
        "unified_as_of_label": unified_dash["unified_as_of_label"],
        "unified_scope_label": unified_dash["unified_scope_label"],
        "unified_centre_choices": unified_dash["unified_centre_choices"],
        "unified_selected_centre_id": unified_dash["unified_selected_centre_id"],
        "unified_custom_start": unified_dash["unified_custom_start"],
        "unified_custom_end": unified_dash["unified_custom_end"],
        "unified_period_choices": unified_dash.get("unified_period_choices") or [],
        "unified_activity_cards": unified_dash["unified_activity_cards"],
        "unified_balance_cards": unified_dash["unified_balance_cards"],
        "unified_recv_distribution": unified_dash["unified_recv_distribution"],
        "unified_payable_breakdown": unified_dash["unified_payable_breakdown"],
        "unified_exception_cards": unified_dash["unified_exception_cards"],
        "unified_trend_months": unified_dash["unified_trend_months"],
        "unified_trend_label": unified_dash["unified_trend_label"],
        "unified_centre_comparison": unified_dash["unified_centre_comparison"],
        "unified_action_centre": unified_dash["unified_action_centre"],
        "unified_action_centre_available": unified_dash[
            "unified_action_centre_available"
        ],
        "unified_diff_caption": unified_dash["unified_diff_caption"],
    }
