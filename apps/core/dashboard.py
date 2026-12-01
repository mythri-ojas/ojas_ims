"""Operations dashboard data assembly.

Enquiry metrics use live queries. Admissions, batches, and finance stay
unavailable until those modules exist. No fabricated KPI values.
"""

from django.db.models import Count, Q
from django.urls import reverse

from apps.batches.models import Batch
from apps.enquiries.models import Enquiry
from common.choices import BatchStatus, EnquiryStatus

DASHBOARD_LIST_LIMIT = 10


def build_dashboard_context():
    """Return template context for the operations dashboard."""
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
    ongoing_batches_count = Batch.objects.filter(status=BatchStatus.ONGOING).count()

    enquiry_list_url = reverse("enquiry_list")
    followup_list_url = reverse("enquiry_followup_list")
    admission_list_url = reverse("admission_list")
    batch_list_url = reverse("batch_list")
    new_enquiries_url = f"{enquiry_list_url}?status={EnquiryStatus.NEW}"
    due_followups_url = f"{followup_list_url}?category=due"
    ongoing_batches_url = f"{batch_list_url}?status=ongoing"

    kpis = [
        {
            "key": "total_admissions",
            "title": "Total Admissions",
            "icon": "bi-mortarboard",
            "tone": "info",
            "available": False,
            "value": None,
            "url": admission_list_url,
            "unavailable_reason": "Admission records are not modelled yet.",
            "dependency": "Admissions Management",
        },
        {
            "key": "total_enquiries",
            "title": "Total Enquiries",
            "icon": "bi-people",
            "tone": "primary",
            "available": True,
            "value": enquiry_stats["total_enquiries"],
            "url": enquiry_list_url,
            "unavailable_reason": "",
            "dependency": "",
        },
        {
            "key": "ongoing_batches",
            "title": "Ongoing Batches",
            "icon": "bi-calendar3",
            "tone": "primary",
            "available": True,
            "value": ongoing_batches_count,
            "url": ongoing_batches_url,
            "unavailable_reason": "",
            "dependency": "",
        },
        {
            "key": "new_enquiries",
            "title": "New Enquiries",
            "icon": "bi-person-plus",
            "tone": "success",
            "available": True,
            "value": enquiry_stats["new_enquiries"],
            "url": new_enquiries_url,
            "unavailable_reason": "",
            "dependency": "",
        },
        {
            "key": "enquiry_follow_ups",
            "title": "Enquiry Follow-ups",
            "icon": "bi-telephone",
            "tone": "warning",
            "available": True,
            "value": follow_up_count,
            "url": due_followups_url,
            "unavailable_reason": "",
            "dependency": "",
        },
        {
            "key": "dues_follow_ups",
            "title": "Dues Follow-ups",
            "icon": "bi-wallet2",
            "tone": "danger",
            "available": False,
            "value": None,
            "url": None,
            "unavailable_reason": "Fee and payment records are not modelled yet.",
            "dependency": "Finance Management",
        },
    ]

    return {
        "page_title": "Operations Dashboard",
        "kpis": kpis,
        "enquiry_follow_ups": follow_ups,
        "enquiry_follow_ups_count": follow_up_count,
        "enquiry_follow_ups_limit": DASHBOARD_LIST_LIMIT,
        "recent_enquiries": recent_enquiries,
        "recent_enquiries_limit": DASHBOARD_LIST_LIMIT,
        "latest_admissions_available": False,
        "action_centre_available": False,
        "finance_section_available": False,
        "preferred_timings_available": False,
        "admission_list_url": admission_list_url,
        "enquiry_list_url": enquiry_list_url,
        "followup_list_url": followup_list_url,
        "due_followups_url": due_followups_url,
        # Approximate query count for documentation and tests:
        # 1 aggregate + 1 follow-up count + 1 follow-up slice + 1 recent list
        # + 1 ongoing batch count.
        "dashboard_query_budget": 5,
    }
