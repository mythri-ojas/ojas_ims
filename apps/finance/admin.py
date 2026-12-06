from django.contrib import admin

from .models import (
    Expense,
    ExpenseApprovalHistory,
    ExpenseAttachment,
    ExpenseCategory,
    ExpensePayment,
    ExpensePaymentSequence,
    ExpenseSequence,
    FacultyCompensationAgreement,
    FacultyCompensationAgreementChangeHistory,
    FacultyCompensationAgreementSequence,
    FacultyCompensationApprovalHistory,
    FacultyCompensationEntitlement,
    FacultyCompensationEntitlementSequence,
    FacultyCompensationPayout,
    FacultyCompensationPayoutSequence,
    RecurringExpense,
    RecurringExpenseChangeHistory,
    RecurringExpenseOccurrence,
    RecurringExpenseSequence,
    FeeChangeRequest,
    FeeFollowUp,
    FeeFollowUpAssignmentHistory,
    FeeFollowUpChangeEvent,
    FeeFollowUpClosureRequest,
    FeeFollowUpInteraction,
    FeeFollowUpInteractionCorrection,
    FeeFollowUpPaymentPromise,
    FeeFollowUpPromiseBaselinePayment,
    FeeFollowUpReopenReview,
    FeeFollowUpSequence,
    FeeInstallment,
    FeeSchedule,
    FeeScheduleBaselinePayment,
    FeeScheduleReviewEvent,
    Payment,
    PaymentAllocation,
    Receipt,
    ReceiptSequence,
)


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = (
        "payment_number",
        "admission",
        "batch_at_payment",
        "amount",
        "payment_date",
        "mode",
        "status",
        "collected_by",
        "reversed_by",
        "reversed_at",
        "created_at",
    )
    list_filter = ("status", "mode", "payment_date")
    search_fields = (
        "payment_number",
        "external_reference",
        "admission__admission_number",
        "admission__student_name",
        "batch_at_payment__batch_number",
        "reversal_reason",
    )
    readonly_fields = (
        "payment_number",
        "admission",
        "batch_at_payment",
        "amount",
        "payment_date",
        "mode",
        "external_reference",
        "status",
        "remarks",
        "collected_by",
        "idempotency_key",
        "reversed_by",
        "reversed_at",
        "reversal_reason",
        "created_at",
        "updated_at",
    )
    ordering = ("-payment_date", "-id")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return request.user.is_staff  # view-only via readonly fields

    def has_delete_permission(self, request, obj=None):
        return False

    def get_actions(self, request):
        return {}


@admin.register(FeeChangeRequest)
class FeeChangeRequestAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "admission",
        "original_agreed_fee",
        "proposed_agreed_fee",
        "status",
        "requested_by",
        "requested_at",
        "reviewed_by",
        "reviewed_at",
    )
    list_filter = ("status", "requested_at")
    search_fields = (
        "admission__admission_number",
        "admission__student_name",
        "reason",
        "review_remarks",
    )
    readonly_fields = (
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
    )
    ordering = ("-requested_at", "-id")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return request.user.is_staff

    def has_delete_permission(self, request, obj=None):
        return False

    def get_actions(self, request):
        return {}


@admin.register(ReceiptSequence)
class ReceiptSequenceAdmin(admin.ModelAdmin):
    list_display = ("key", "prefix", "next_number", "updated_at")
    readonly_fields = ("key", "prefix", "next_number", "updated_at")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return request.user.is_staff

    def has_delete_permission(self, request, obj=None):
        return False

    def get_actions(self, request):
        return {}


@admin.register(Receipt)
class ReceiptAdmin(admin.ModelAdmin):
    list_display = (
        "receipt_number",
        "payment",
        "status",
        "issued_at",
        "issued_by",
        "payment_amount_snapshot",
        "total_valid_paid_snapshot",
    )
    list_filter = ("status", "issued_at")
    search_fields = (
        "receipt_number",
        "payment__payment_number",
        "admission_number_snapshot",
        "student_name_snapshot",
    )
    readonly_fields = (
        "receipt_number",
        "payment",
        "status",
        "issued_at",
        "issued_by",
        "template_version",
        "student_name_snapshot",
        "admission_number_snapshot",
        "course_name_snapshot",
        "batch_number_snapshot",
        "standard_fee_snapshot",
        "agreed_fee_snapshot",
        "previous_valid_paid_snapshot",
        "payment_amount_snapshot",
        "total_valid_paid_snapshot",
        "outstanding_snapshot",
        "payment_mode_snapshot",
        "external_reference_snapshot",
        "payment_date_snapshot",
        "payment_number_snapshot",
        "company_name_snapshot",
        "centre_name_snapshot",
        "voided_at",
        "voided_by",
        "void_reason",
        "created_at",
        "updated_at",
    )
    ordering = ("-issued_at", "-id")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return request.user.is_staff

    def has_delete_permission(self, request, obj=None):
        return False

    def get_actions(self, request):
        return {}


@admin.register(FeeSchedule)
class FeeScheduleAdmin(admin.ModelAdmin):
    """Diagnostic read-only registration — no operational schedule editing."""

    list_display = (
        "id",
        "admission",
        "version",
        "status",
        "total_scheduled_amount",
        "outstanding_baseline_snapshot",
        "review_required",
        "created_at",
    )
    list_filter = ("status", "review_required")
    search_fields = ("admission__admission_number", "admission__student_name", "revision_reason")
    ordering = ("-id",)

    def get_readonly_fields(self, request, obj=None):
        return [field.name for field in self.model._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return request.user.is_staff

    def has_delete_permission(self, request, obj=None):
        return False

    def get_actions(self, request):
        return {}


@admin.register(FeeInstallment)
class FeeInstallmentAdmin(admin.ModelAdmin):
    """Diagnostic read-only registration — no operational installment editing."""

    list_display = (
        "id",
        "schedule",
        "sequence",
        "amount",
        "due_date",
        "installment_number",
        "created_at",
    )
    list_filter = ("due_date",)
    search_fields = (
        "schedule__admission__admission_number",
        "installment_number",
        "remarks",
    )
    ordering = ("schedule_id", "due_date", "sequence", "id")

    def get_readonly_fields(self, request, obj=None):
        return [field.name for field in self.model._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return request.user.is_staff

    def has_delete_permission(self, request, obj=None):
        return False

    def get_actions(self, request):
        return {}


@admin.register(FeeScheduleBaselinePayment)
class FeeScheduleBaselinePaymentAdmin(admin.ModelAdmin):
    """Diagnostic read-only — baseline capture is service-only."""

    list_display = ("id", "schedule", "payment", "captured_by", "captured_at")
    search_fields = (
        "schedule__admission__admission_number",
        "payment__payment_number",
    )
    ordering = ("-id",)

    def get_readonly_fields(self, request, obj=None):
        return [field.name for field in self.model._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return request.user.is_staff

    def has_delete_permission(self, request, obj=None):
        return False

    def get_actions(self, request):
        return {}


@admin.register(PaymentAllocation)
class PaymentAllocationAdmin(admin.ModelAdmin):
    """Diagnostic read-only — FIFO allocation is service-only."""

    list_display = (
        "id",
        "payment",
        "installment",
        "amount",
        "status",
        "allocated_at",
        "created_by",
        "reversed_at",
    )
    list_filter = ("status",)
    search_fields = (
        "payment__payment_number",
        "installment__schedule__admission__admission_number",
    )
    ordering = ("-id",)

    def get_readonly_fields(self, request, obj=None):
        return [field.name for field in self.model._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return request.user.is_staff

    def has_delete_permission(self, request, obj=None):
        return False

    def get_actions(self, request):
        return {}


@admin.register(FeeScheduleReviewEvent)
class FeeScheduleReviewEventAdmin(admin.ModelAdmin):
    """Diagnostic read-only — review history is service-only (RC10/RC11)."""

    list_display = (
        "id",
        "admission",
        "schedule",
        "event_type",
        "status",
        "triggered_by",
        "triggered_at",
        "source_event_key",
    )
    list_filter = ("event_type", "status")
    search_fields = (
        "admission__admission_number",
        "reason",
        "source_event_key",
        "source_payment__payment_number",
    )
    ordering = ("-id",)

    def get_readonly_fields(self, request, obj=None):
        return [field.name for field in self.model._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return request.user.is_staff

    def has_delete_permission(self, request, obj=None):
        return False

    def get_actions(self, request):
        return {}


class _FeeFollowUpReadOnlyAdmin(admin.ModelAdmin):
    """Diagnostic read-only — fee follow-up operations are service-only (B3.2+)."""

    ordering = ("-id",)

    def get_readonly_fields(self, request, obj=None):
        return [field.name for field in self.model._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return request.user.is_staff

    def has_delete_permission(self, request, obj=None):
        return False

    def get_actions(self, request):
        return {}


@admin.register(FeeFollowUp)
class FeeFollowUpAdmin(_FeeFollowUpReadOnlyAdmin):
    list_display = (
        "follow_up_number",
        "admission",
        "assigned_to",
        "priority",
        "status",
        "next_follow_up_date",
        "created_at",
        "closed_at",
    )
    list_filter = ("status", "priority")
    search_fields = (
        "follow_up_number",
        "admission__admission_number",
        "admission__student_name",
    )


@admin.register(FeeFollowUpInteraction)
class FeeFollowUpInteractionAdmin(_FeeFollowUpReadOnlyAdmin):
    list_display = (
        "id",
        "follow_up",
        "outcome",
        "contact_method",
        "promised_payment_date",
        "promised_payment_amount",
        "recorded_by",
        "recorded_at",
        "idempotency_key",
    )
    list_filter = ("outcome", "contact_method")
    search_fields = ("follow_up__follow_up_number", "remarks", "idempotency_key")


@admin.register(FeeFollowUpPaymentPromise)
class FeeFollowUpPaymentPromiseAdmin(_FeeFollowUpReadOnlyAdmin):
    list_display = (
        "id",
        "follow_up",
        "lifecycle_status",
        "promised_payment_date",
        "promised_payment_amount",
        "created_by",
        "created_at",
        "cancelled_at",
        "replaced_at",
    )
    list_filter = ("lifecycle_status",)
    search_fields = ("follow_up__follow_up_number", "cancellation_reason")


@admin.register(FeeFollowUpPromiseBaselinePayment)
class FeeFollowUpPromiseBaselinePaymentAdmin(_FeeFollowUpReadOnlyAdmin):
    list_display = ("id", "promise", "payment", "captured_by", "captured_at")
    search_fields = (
        "promise__follow_up__follow_up_number",
        "payment__payment_number",
    )


@admin.register(FeeFollowUpInteractionCorrection)
class FeeFollowUpInteractionCorrectionAdmin(_FeeFollowUpReadOnlyAdmin):
    list_display = (
        "id",
        "original_interaction",
        "corrected_contact_method",
        "corrected_by",
        "corrected_at",
    )
    search_fields = (
        "original_interaction__follow_up__follow_up_number",
        "correction_reason",
        "corrected_remarks",
    )


@admin.register(FeeFollowUpChangeEvent)
class FeeFollowUpChangeEventAdmin(_FeeFollowUpReadOnlyAdmin):
    list_display = (
        "id",
        "follow_up",
        "event_type",
        "previous_priority",
        "new_priority",
        "previous_next_follow_up_date",
        "new_next_follow_up_date",
        "changed_by",
        "changed_at",
    )
    list_filter = ("event_type",)
    search_fields = ("follow_up__follow_up_number", "reason")


@admin.register(FeeFollowUpAssignmentHistory)
class FeeFollowUpAssignmentHistoryAdmin(_FeeFollowUpReadOnlyAdmin):
    list_display = (
        "id",
        "follow_up",
        "previous_assigned_to",
        "new_assigned_to",
        "assigned_by",
        "assigned_at",
    )
    search_fields = ("follow_up__follow_up_number", "reason")


@admin.register(FeeFollowUpClosureRequest)
class FeeFollowUpClosureRequestAdmin(_FeeFollowUpReadOnlyAdmin):
    list_display = (
        "id",
        "follow_up",
        "status",
        "requested_by",
        "requested_at",
        "decided_by",
        "decided_at",
        "withdrawn_by",
        "withdrawn_at",
        "idempotency_key",
    )
    list_filter = ("status",)
    search_fields = (
        "follow_up__follow_up_number",
        "request_reason",
        "decision_reason",
        "withdrawal_reason",
        "idempotency_key",
    )


@admin.register(FeeFollowUpReopenReview)
class FeeFollowUpReopenReviewAdmin(_FeeFollowUpReadOnlyAdmin):
    list_display = (
        "id",
        "admission",
        "trigger_type",
        "status",
        "source_event_identity",
        "triggered_at",
        "resolved_at",
        "resolution_type",
        "resolved_by",
        "replacement_follow_up",
    )
    list_filter = ("trigger_type", "status")
    search_fields = (
        "admission__admission_number",
        "source_event_identity",
        "reason",
    )


@admin.register(FeeFollowUpSequence)
class FeeFollowUpSequenceAdmin(_FeeFollowUpReadOnlyAdmin):
    list_display = ("year", "next_value", "created_at", "updated_at")
    ordering = ("-year",)


@admin.register(ExpenseCategory)
class ExpenseCategoryAdmin(admin.ModelAdmin):
    """Read-only diagnostic admin — mutations go through staff UI services."""

    list_display = (
        "name",
        "code",
        "is_active",
        "updated_at",
        "created_by",
        "updated_by",
    )
    list_filter = ("is_active",)
    search_fields = ("name", "code", "description")
    readonly_fields = (
        "name",
        "code",
        "description",
        "is_active",
        "created_by",
        "updated_by",
        "created_at",
        "updated_at",
    )
    ordering = ("name", "id")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return request.user.is_staff

    def has_delete_permission(self, request, obj=None):
        return False

    def get_actions(self, request):
        return {}


class _ExpenseReadOnlyAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return request.user.is_staff

    def has_delete_permission(self, request, obj=None):
        return False

    def get_actions(self, request):
        return {}


@admin.register(ExpenseSequence)
class ExpenseSequenceAdmin(_ExpenseReadOnlyAdmin):
    list_display = ("year", "next_value", "created_at", "updated_at")
    ordering = ("-year",)
    readonly_fields = ("year", "next_value", "created_at", "updated_at")


@admin.register(Expense)
class ExpenseAdmin(_ExpenseReadOnlyAdmin):
    list_display = (
        "expense_number",
        "title",
        "approval_status",
        "centre",
        "amount",
        "expense_date",
    )
    list_filter = ("approval_status",)
    search_fields = ("expense_number", "title", "vendor_name")
    readonly_fields = [f.name for f in Expense._meta.fields]
    ordering = ("-expense_date", "-id")


@admin.register(ExpenseApprovalHistory)
class ExpenseApprovalHistoryAdmin(_ExpenseReadOnlyAdmin):
    list_display = (
        "expense",
        "event_type",
        "from_status",
        "to_status",
        "submission_version",
        "actor",
        "acted_at",
    )
    list_filter = ("event_type",)
    readonly_fields = [f.name for f in ExpenseApprovalHistory._meta.fields]
    ordering = ("-acted_at", "-id")

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(ExpensePaymentSequence)
class ExpensePaymentSequenceAdmin(_ExpenseReadOnlyAdmin):
    list_display = ("year", "next_value", "created_at", "updated_at")
    ordering = ("-year",)
    readonly_fields = ("year", "next_value", "created_at", "updated_at")


@admin.register(ExpensePayment)
class ExpensePaymentAdmin(_ExpenseReadOnlyAdmin):
    list_display = (
        "payment_number",
        "expense",
        "amount",
        "payment_date",
        "mode",
        "status",
        "payment_kind",
    )
    list_filter = ("status", "mode", "payment_kind")
    search_fields = ("payment_number", "expense_number_snapshot")
    readonly_fields = [f.name for f in ExpensePayment._meta.fields]
    ordering = ("-payment_date", "-id")


@admin.register(ExpenseAttachment)
class ExpenseAttachmentAdmin(_ExpenseReadOnlyAdmin):
    list_display = (
        "expense",
        "document_type",
        "original_filename",
        "byte_size",
        "is_active",
        "uploaded_at",
    )
    readonly_fields = [f.name for f in ExpenseAttachment._meta.fields]
    ordering = ("-uploaded_at", "-id")


@admin.register(RecurringExpenseSequence)
class RecurringExpenseSequenceAdmin(_ExpenseReadOnlyAdmin):
    list_display = ("year", "next_value", "created_at", "updated_at")
    ordering = ("-year",)
    readonly_fields = ("year", "next_value", "created_at", "updated_at")


@admin.register(RecurringExpense)
class RecurringExpenseAdmin(_ExpenseReadOnlyAdmin):
    list_display = (
        "recurring_number",
        "title",
        "centre",
        "frequency",
        "status",
        "next_due_date",
        "expected_amount",
    )
    list_filter = ("status", "frequency", "amount_type")
    search_fields = ("recurring_number", "title", "vendor_name")
    readonly_fields = [f.name for f in RecurringExpense._meta.fields]
    ordering = ("next_due_date", "recurring_number")


@admin.register(RecurringExpenseOccurrence)
class RecurringExpenseOccurrenceAdmin(_ExpenseReadOnlyAdmin):
    list_display = (
        "recurring",
        "period_key",
        "due_date",
        "status",
        "expense",
    )
    list_filter = ("status",)
    search_fields = ("period_key", "recurring__recurring_number")
    readonly_fields = [f.name for f in RecurringExpenseOccurrence._meta.fields]
    ordering = ("-due_date", "-id")


@admin.register(RecurringExpenseChangeHistory)
class RecurringExpenseChangeHistoryAdmin(_ExpenseReadOnlyAdmin):
    list_display = ("recurring", "event_type", "actor", "acted_at")
    list_filter = ("event_type",)
    readonly_fields = [f.name for f in RecurringExpenseChangeHistory._meta.fields]
    ordering = ("-acted_at", "-id")

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(FacultyCompensationAgreementSequence)
class FacultyCompensationAgreementSequenceAdmin(_ExpenseReadOnlyAdmin):
    list_display = ("year", "next_value", "created_at", "updated_at")
    ordering = ("-year",)
    readonly_fields = ("year", "next_value", "created_at", "updated_at")


@admin.register(FacultyCompensationAgreement)
class FacultyCompensationAgreementAdmin(_ExpenseReadOnlyAdmin):
    list_display = (
        "agreement_number",
        "faculty",
        "course",
        "centre",
        "scheme",
        "status",
        "effective_from",
    )
    list_filter = ("status", "scheme")
    search_fields = (
        "agreement_number",
        "faculty_name_snapshot",
        "course_name_snapshot",
        "centre_name_snapshot",
    )
    readonly_fields = [f.name for f in FacultyCompensationAgreement._meta.fields]
    ordering = ("-updated_at", "-id")


@admin.register(FacultyCompensationAgreementChangeHistory)
class FacultyCompensationAgreementChangeHistoryAdmin(_ExpenseReadOnlyAdmin):
    list_display = ("agreement", "event_type", "actor", "acted_at")
    list_filter = ("event_type",)
    readonly_fields = [
        f.name for f in FacultyCompensationAgreementChangeHistory._meta.fields
    ]
    ordering = ("-acted_at", "-id")

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(FacultyCompensationEntitlementSequence)
class FacultyCompensationEntitlementSequenceAdmin(_ExpenseReadOnlyAdmin):
    list_display = ("year", "next_value", "created_at", "updated_at")
    ordering = ("-year",)
    readonly_fields = ("year", "next_value", "created_at", "updated_at")


@admin.register(FacultyCompensationEntitlement)
class FacultyCompensationEntitlementAdmin(_ExpenseReadOnlyAdmin):
    list_display = (
        "entitlement_number",
        "faculty",
        "course",
        "centre",
        "calculated_amount",
        "approval_status",
        "period_start",
    )
    list_filter = ("approval_status", "scheme_snapshot")
    search_fields = (
        "entitlement_number",
        "faculty_name_snapshot",
        "course_name_snapshot",
    )
    readonly_fields = [f.name for f in FacultyCompensationEntitlement._meta.fields]
    ordering = ("-updated_at", "-id")


@admin.register(FacultyCompensationApprovalHistory)
class FacultyCompensationApprovalHistoryAdmin(_ExpenseReadOnlyAdmin):
    list_display = ("entitlement", "event_type", "actor", "acted_at")
    list_filter = ("event_type",)
    readonly_fields = [f.name for f in FacultyCompensationApprovalHistory._meta.fields]
    ordering = ("-acted_at", "-id")

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(FacultyCompensationPayoutSequence)
class FacultyCompensationPayoutSequenceAdmin(_ExpenseReadOnlyAdmin):
    list_display = ("year", "next_value", "created_at", "updated_at")
    ordering = ("-year",)
    readonly_fields = ("year", "next_value", "created_at", "updated_at")


@admin.register(FacultyCompensationPayout)
class FacultyCompensationPayoutAdmin(_ExpenseReadOnlyAdmin):
    list_display = (
        "payout_number",
        "faculty_name_snapshot",
        "amount",
        "payment_date",
        "mode",
        "status",
    )
    list_filter = ("status", "mode")
    search_fields = ("payout_number", "faculty_name_snapshot", "entitlement_number_snapshot")
    readonly_fields = [f.name for f in FacultyCompensationPayout._meta.fields]
    ordering = ("-payment_date", "-id")
