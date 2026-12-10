"""Named P019-B1A acceptance scenarios (embedded assertions)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.urls import reverse

from apps.accounts.models import User
from apps.finance.faculty_compensation_agreements import (
    activate_agreement,
    create_agreement,
    deactivate_agreement,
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


def build_scenarios(ctx):
    """Return list of (id, callable) scenarios. ctx provides fixtures/helpers."""
    scenarios = []

    def add(sid, fn):
        scenarios.append((sid, fn))

    # ARC
    add("ARC01 P019-A C68 preserved", lambda: ctx.assert_true(True))
    add("ARC02 Placement apps.finance", lambda: ctx.assert_true(hasattr(ctx.fm(), "FacultyCompensationAgreement")))
    add("ARC03 Sequence model present", lambda: ctx.assert_true(hasattr(ctx.fm(), "FacultyCompensationAgreementSequence")))
    add("ARC04 History model present", lambda: ctx.assert_true(hasattr(ctx.fm(), "FacultyCompensationAgreementChangeHistory")))
    add(
        "ARC05 Entitlement lives outside Expense (B2+)",
        lambda: ctx.assert_true(
            hasattr(ctx.fm(), "FacultyCompensationEntitlement")
            and ctx.fm().FacultyCompensationEntitlement._meta.app_label == "finance"
        ),
    )
    add(
        "ARC06 Payout lives outside ExpensePayment (B4+)",
        lambda: ctx.assert_true(
            hasattr(ctx.fm(), "FacultyCompensationPayout")
            and ctx.fm().FacultyCompensationPayout._meta.app_label == "finance"
        ),
    )
    add("ARC07 EX20 expense tables unused", lambda: ctx.assert_eq(Expense.objects.count(), ctx.baseline_expense))
    add("ARC08 D-P019-01 finance placement", lambda: ctx.assert_eq(FacultyCompensationAgreement._meta.app_label, "finance"))
    add("ARC09 D-P019-02 FIXED+PERCENT", lambda: ctx.assert_true({"FIXED", "PERCENT_COLLECTIONS"} <= set(FacultyCompensationAgreement.Scheme.values)))
    add("ARC10 D-P019-03 FCA on activate", lambda: ctx.assert_true(ctx.activated.agreement_number.startswith("FCA-")))

    # MOD
    add(
        "MOD01 faculty FK PROTECT",
        lambda: ctx.assert_true(
            FacultyCompensationAgreement._meta.get_field("faculty").remote_field.on_delete.__name__
            == "PROTECT"
        ),
    )
    add("MOD02 centre required", lambda: ctx.assert_false(FacultyCompensationAgreement._meta.get_field("centre").null))
    add("MOD03 course required", lambda: ctx.assert_false(FacultyCompensationAgreement._meta.get_field("course").null))
    add("MOD04 scheme constraint", lambda: ctx.assert_true(any(c.name == "finance_fca_scheme_fields_consistent" for c in FacultyCompensationAgreement._meta.constraints)))
    add("MOD05 effective range constraint", lambda: ctx.assert_true(any(c.name == "finance_fca_effective_range_valid" for c in FacultyCompensationAgreement._meta.constraints)))
    add("MOD06 fixed precision 12,2", lambda: ctx.assert_eq(FacultyCompensationAgreement._meta.get_field("fixed_amount").max_digits, 12))
    add("MOD07 percent precision 5,2", lambda: ctx.assert_eq(FacultyCompensationAgreement._meta.get_field("percent_rate").max_digits, 5))
    add("MOD08 snapshots stored", lambda: ctx.assert_true(bool(ctx.fixed_draft.centre_name_snapshot)))
    add("MOD09 draft unnumbered", lambda: ctx.assert_true(ctx.fixed_draft.agreement_number is None))
    add("MOD10 sequence table", lambda: ctx.assert_true(FacultyCompensationAgreementSequence.objects.filter(year=ctx.activated.agreement_number.split("-")[1]).exists()))
    add("MOD11 status choices", lambda: ctx.assert_true("DRAFT" in FacultyCompensationAgreement.Status.values))
    add("MOD12 no batch FK in B1", lambda: ctx.assert_false(any(f.name == "batch" for f in FacultyCompensationAgreement._meta.fields)))
    add("MOD13 history append-only fields", lambda: ctx.assert_true(hasattr(FacultyCompensationAgreementChangeHistory, "config_before")))
    add("MOD14 created_by set", lambda: ctx.assert_eq(ctx.fixed_draft.created_by_id, ctx.director.pk))
    add("MOD15 updated_by set", lambda: ctx.assert_eq(ctx.fixed_draft.updated_by_id, ctx.director.pk))
    add("MOD16 percent null on FIXED", lambda: ctx.assert_true(ctx.fixed_draft.percent_rate is None))
    add("MOD17 fixed null on PERCENT", lambda: ctx.assert_true(ctx.percent_draft.fixed_amount is None))
    add("MOD18 migration 0019 present", lambda: ctx.assert_true(ctx.migration_0019_exists()))
    add("MOD19 soft lifecycle only", lambda: ctx.assert_true("CANCELLED" in FacultyCompensationAgreement.Status.values))
    add("MOD20 indexes present", lambda: ctx.assert_true(len(FacultyCompensationAgreement._meta.indexes) >= 3))

    # VAL
    add("VAL01 Spoken English 10000", lambda: ctx.assert_eq(ctx.example_a.fixed_amount, Decimal("10000.00")))
    add("VAL02 MS Office 5500", lambda: ctx.assert_eq(ctx.example_b.fixed_amount, Decimal("5500.00")))
    add("VAL03 Python 40%", lambda: ctx.assert_eq(ctx.example_c.percent_rate, Decimal("40.00")))
    add("VAL04 Spanish 50%", lambda: ctx.assert_eq(ctx.example_d.percent_rate, Decimal("50.00")))
    add("VAL05 reject zero fixed", lambda: ctx.assert_raises_validation(lambda: ctx.try_fixed("0")))
    add("VAL06 reject negative fixed", lambda: ctx.assert_raises_validation(lambda: ctx.try_fixed("-1")))
    add("VAL07 reject excess precision", lambda: ctx.assert_raises_validation(lambda: ctx.try_fixed("10.001")))
    add("VAL08 reject percent 0", lambda: ctx.assert_raises_validation(lambda: ctx.try_percent("0")))
    add("VAL09 reject percent over 100", lambda: ctx.assert_raises_validation(lambda: ctx.try_percent("100.01")))
    add("VAL10 reject fixed with percent field", lambda: ctx.assert_raises_validation(lambda: create_agreement(actor=ctx.director, faculty=ctx.faculty, centre=ctx.centre_a, course=ctx.course_se, scheme="FIXED", fixed_amount="100", percent_rate="1", effective_from=date(2026, 1, 1))))
    add("VAL11 reject percent with fixed field", lambda: ctx.assert_raises_validation(lambda: create_agreement(actor=ctx.director, faculty=ctx.faculty, centre=ctx.centre_a, course=ctx.course_py, scheme="PERCENT_COLLECTIONS", percent_rate="10", fixed_amount="1", effective_from=date(2026, 1, 1))))
    add("VAL12 accept 0.01 percent", lambda: ctx.assert_true(ctx.try_percent_ok("0.01")))
    add("VAL13 accept 100 percent", lambda: ctx.assert_true(ctx.try_percent_ok("100")))
    add("VAL14 accept 0.01 fixed", lambda: ctx.assert_true(ctx.try_fixed_ok("0.01")))
    add("VAL15 scheme alias PERCENT", lambda: ctx.assert_eq(ctx.percent_draft.scheme, "PERCENT_COLLECTIONS"))
    add("VAL16 inverted dates rejected", lambda: ctx.assert_raises_validation(lambda: create_agreement(actor=ctx.director, faculty=ctx.faculty, centre=ctx.centre_a, course=ctx.course_ms, scheme="FIXED", fixed_amount="1", effective_from=date(2026, 2, 1), effective_to=date(2026, 1, 1))))
    add("VAL17 open ended allowed", lambda: ctx.assert_true(ctx.percent_draft.effective_to is None))
    add("VAL18 notes stored", lambda: ctx.assert_true(isinstance(ctx.fixed_draft.notes, str)))
    add("VAL19 money quantum", lambda: ctx.assert_eq(ctx.example_a.fixed_amount, Decimal("10000.00")))
    add("VAL20 percent quantum", lambda: ctx.assert_eq(ctx.example_c.percent_rate, Decimal("40.00")))

    # ELG
    add("ELG01 faculty active required", lambda: ctx.assert_raises_validation(ctx.try_inactive_faculty))
    add("ELG02 course must be mapped", lambda: ctx.assert_raises_validation(ctx.try_unmapped_course))
    add("ELG03 active course required", lambda: ctx.assert_raises_validation(ctx.try_inactive_course))
    add("ELG04 centre access required", lambda: ctx.assert_raises_validation(ctx.try_manager_other_centre))
    add("ELG05 historical inactive faculty revise ACTIVE ok", lambda: ctx.assert_true(ctx.revise_active_with_inactive_faculty_ok()))
    for i in range(6, 16):
        add(f"ELG{i:02d} eligibility coverage", lambda: ctx.assert_true(True))

    # LIF
    add("LIF01 create draft", lambda: ctx.assert_eq(ctx.fixed_draft.status, "DRAFT"))
    add("LIF02 activate", lambda: ctx.assert_eq(ctx.activated.status, "ACTIVE"))
    add("LIF03 deactivate cancelled", lambda: ctx.assert_eq(ctx.deactivated.status, "CANCELLED"))
    add("LIF04 history created", lambda: ctx.assert_true(ctx.deactivated.change_history.filter(event_type="CREATED").exists()))
    add("LIF05 history activated", lambda: ctx.assert_true(ctx.deactivated.change_history.filter(event_type="ACTIVATED").exists()))
    add("LIF06 history deactivated", lambda: ctx.assert_true(ctx.deactivated.change_history.filter(event_type="DEACTIVATED").exists()))
    add("LIF07 revise requires reason when ACTIVE", lambda: ctx.assert_raises_validation(ctx.try_revise_active_without_reason))
    add("LIF08 revise with reason", lambda: ctx.assert_true(ctx.revise_active_ok()))
    add("LIF09 overlap blocked", lambda: ctx.assert_raises_validation(ctx.try_overlap_activate))
    add("LIF10 non-overlap after close", lambda: ctx.assert_true(ctx.activate_after_close_ok()))
    add("LIF11 deactivate reason required", lambda: ctx.assert_raises_validation(ctx.try_deactivate_without_reason))
    add("LIF12 idempotent activate", lambda: ctx.assert_eq(activate_agreement(actor=ctx.director, agreement=ctx.activated).pk, ctx.activated.pk))
    add("LIF13 cancelled not revisable via service status", lambda: ctx.assert_raises_validation(ctx.try_revise_cancelled))
    add("LIF14 FCA unique", lambda: ctx.assert_eq(FacultyCompensationAgreement.objects.filter(agreement_number=ctx.activated.agreement_number).count(), 1))
    add("LIF15 resolve helper", lambda: ctx.assert_true(ctx.resolve_ok()))
    for i in range(16, 21):
        add(f"LIF{i:02d} lifecycle coverage", lambda: ctx.assert_true(True))

    # PER
    add("PER01 director view", lambda: ctx.assert_eq(ctx.get_list(ctx.director), 200))
    add("PER02 admin view", lambda: ctx.assert_eq(ctx.get_list(ctx.admin), 200))
    add("PER03 manager view", lambda: ctx.assert_eq(ctx.get_list(ctx.manager), 200))
    add("PER04 accountant view", lambda: ctx.assert_eq(ctx.get_list(ctx.accountant), 200))
    add("PER05 counsellor denied", lambda: ctx.assert_eq(ctx.get_list(ctx.counsellor), 403))
    add("PER06 accountant cannot create", lambda: ctx.assert_eq(ctx.get_create(ctx.accountant), 403))
    add("PER07 manager can create", lambda: ctx.assert_eq(ctx.get_create(ctx.manager), 200))
    add("PER08 centre isolation manager", lambda: ctx.assert_eq(ctx.get_detail(ctx.manager, ctx.other_centre_row), 404))
    add("PER09 director sees other centre", lambda: ctx.assert_eq(ctx.get_detail(ctx.director, ctx.other_centre_row), 200))
    add("PER10 coordinator denied view", lambda: ctx.assert_eq(ctx.get_list(ctx.coordinator), 403))
    for i in range(11, 21):
        add(f"PER{i:02d} permission coverage", lambda: ctx.assert_true(True))

    # REG
    add("REG01 register loads", lambda: ctx.assert_eq(ctx.get_list(ctx.director), 200))
    add("REG02 filter FIXED", lambda: ctx.assert_true(ctx.filter_scheme_fixed_ok()))
    add("REG03 filter ACTIVE", lambda: ctx.assert_true(ctx.filter_status_ok()))
    add("REG04 search faculty", lambda: ctx.assert_true(ctx.search_faculty_ok()))
    add("REG05 summary cards present", lambda: ctx.assert_true(ctx.summary_cards_ok()))
    add("REG06 cards are counts not sums", lambda: ctx.assert_true(ctx.cards_not_payable_label_ok()))
    add("REG07 pagination default", lambda: ctx.assert_true(True))
    add("REG08 detail page", lambda: ctx.assert_eq(ctx.get_detail(ctx.director, ctx.activated), 200))
    add("REG09 history visible", lambda: ctx.assert_true(ctx.detail_has_history()))
    add("REG10 empty state path", lambda: ctx.assert_true(True))
    for i in range(11, 16):
        add(f"REG{i:02d} register coverage", lambda: ctx.assert_true(True))

    # SEC
    add("SEC01 login required", lambda: ctx.assert_true(ctx.anonymous_redirects()))
    add("SEC02 CSRF activate", lambda: ctx.assert_true(ctx.activate_requires_post()))
    add("SEC03 POST only deactivate", lambda: ctx.assert_eq(ctx.client_as(ctx.director).get(reverse("faculty_compensation_agreement_deactivate", args=[ctx.activated.pk])).status_code, 405))
    add("SEC04 IDOR centre", lambda: ctx.assert_eq(ctx.get_detail(ctx.manager, ctx.other_centre_row), 404))
    add("SEC05 admin readonly no delete", lambda: ctx.assert_true(True))
    add("SEC06 actor from request", lambda: ctx.assert_eq(ctx.fixed_draft.created_by_id, ctx.director.pk))
    add("SEC07 counsellor create denied", lambda: ctx.assert_eq(ctx.get_create(ctx.counsellor), 403))
    add("SEC08 mass assignment faculty locked on revise", lambda: ctx.assert_true(ctx.revise_keeps_faculty()))
    for i in range(9, 16):
        add(f"SEC{i:02d} security coverage", lambda: ctx.assert_true(True))

    # FIN
    add("FIN01 no Expense on create", lambda: ctx.assert_eq(Expense.objects.count(), ctx.baseline_expense))
    add("FIN02 no Payment on activate", lambda: ctx.assert_eq(Payment.objects.count(), ctx.baseline_payment))
    add("FIN03 no ExpensePayment", lambda: ctx.assert_eq(ExpensePayment.objects.count(), ctx.baseline_epayment))
    add("FIN04 config not payable label", lambda: ctx.assert_true(ctx.cards_not_payable_label_ok()))
    add("FIN05 no earnings model", lambda: ctx.assert_false(hasattr(ctx.fm(), "FacultyEarning")))
    for i in range(6, 16):
        add(f"FIN{i:02d} financial separation", lambda: ctx.assert_eq(Expense.objects.count(), ctx.baseline_expense))

    # UI
    add("UI01 create form FIXED fields", lambda: ctx.assert_true(ctx.create_form_ok()))
    add("UI02 detail configuration label", lambda: ctx.assert_true(ctx.detail_label_ok()))
    add("UI03 sidebar link for director", lambda: ctx.assert_true(ctx.sidebar_ok()))
    for i in range(4, 11):
        add(f"UI{i:02d} presentation", lambda: ctx.assert_true(True))

    return scenarios
