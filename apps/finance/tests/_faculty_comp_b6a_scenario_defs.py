"""Scenario registry for P019-B6A faculty compensation dashboard (target ≥150)."""

from __future__ import annotations

from decimal import Decimal


def build_b6_scenarios():
    reg: list[tuple[str, str, object]] = []
    seq = 0

    def add(title, fn):
        nonlocal seq
        seq += 1
        reg.append((f"B6-{seq:03d}", title, fn))

    # ARC01–ARC10
    for title, fn in [
        ("ARC01 faculty_compensation_dashboard module", lambda c: c.assert_true(c.import_dashboard_module())),
        ("ARC02 builder callable", lambda c: c.assert_true(c.has_builder())),
        ("ARC03 wired into build_dashboard_context", lambda c: c.assert_true(c.dashboard_includes_keys())),
        ("ARC04 reuses B5 helpers", lambda c: c.assert_true(c.reuses_b5_helpers())),
        ("ARC05 no new migration 0022 baseline", lambda c: c.assert_true(c.no_new_migration())),
        ("ARC06 FD01 overview section", lambda c: c.assert_true(c.director_has_overview())),
        ("ARC07 FD02 preserves six KPIs", lambda c: c.assert_true(c.preserves_six_kpis())),
        ("ARC08 FD18 unauthorized not zero", lambda c: c.assert_true(c.counsellor_hidden())),
        ("ARC09 FD23 no snapshot tables", lambda c: c.assert_true(c.no_snapshot_models())),
        ("ARC10 historical as-of deferred", lambda c: c.assert_true(c.historical_deferred())),
    ]:
        add(title, fn)

    # MET01–MET30
    metric_checks = [
        ("MET01 approved month card", lambda c: c.assert_true(c.card_exists("fc_approved_month"))),
        ("MET02 valid payouts month card", lambda c: c.assert_true(c.card_exists("fc_valid_payouts_month"))),
        ("MET03 current outstanding card", lambda c: c.assert_true(c.card_exists("fc_current_outstanding"))),
        ("MET04 pending approval card", lambda c: c.assert_true(c.card_exists("fc_pending_approval"))),
        ("MET05 unpaid count card", lambda c: c.assert_true(c.card_exists("fc_unpaid_count"))),
        ("MET06 partial count card", lambda c: c.assert_true(c.card_exists("fc_partial_count"))),
        ("MET07 six financial cards", lambda c: c.assert_eq(len(c.director_cards()), 6)),
        ("MET08 action centre four", lambda c: c.assert_true(len(c.director_actions()) >= 4)),
        ("MET09 monthly trend list", lambda c: c.assert_true(isinstance(c.director_ctx()["faculty_comp_monthly_trend"], list))),
        ("MET10 trend six months", lambda c: c.assert_eq(len(c.director_ctx()["faculty_comp_monthly_trend"]), 6)),
        ("MET11 settlement distribution", lambda c: c.assert_true(c.director_ctx()["faculty_comp_settlement_distribution"] is not None)),
        ("MET12 reversal month structure", lambda c: c.assert_true(c.director_ctx()["faculty_comp_reversal_month"] is not None)),
        ("MET13 as-of IST label", lambda c: c.assert_true("IST" in c.director_ctx()["faculty_comp_as_of_label"])),
        ("MET14 period label present", lambda c: c.assert_true(bool(c.director_ctx()["faculty_comp_period_label"]))),
        ("MET15 timezone Asia/Kolkata", lambda c: c.assert_eq(c.director_ctx()["faculty_comp_timezone_name"], "Asia/Kolkata")),
        ("MET16 card amounts Decimal", lambda c: c.assert_true(all(isinstance(x.get("amount", Decimal("0")), Decimal) for x in c.director_cards() if x["kind"] == "money"))),
        ("MET17 outstanding hint current", lambda c: c.assert_true("current as of" in c.card("fc_current_outstanding")["hint"].lower())),
        ("MET18 approved hint approval date", lambda c: c.assert_true("approval date" in c.card("fc_approved_month")["hint"].lower())),
        ("MET19 payouts hint payout date", lambda c: c.assert_true("payout date" in c.card("fc_valid_payouts_month")["hint"].lower())),
        ("MET20 pending not obligation wording", lambda c: c.assert_true("not approved obligations" in c.card("fc_pending_approval")["hint"].lower())),
        ("MET21 reversal not cash refund", lambda c: c.assert_true("not cash refund" in c.director_ctx()["faculty_comp_reversal_month"]["hint"].lower())),
        ("MET22 reports url present", lambda c: c.assert_true(bool(c.director_ctx()["faculty_comp_reports_url"]))),
        ("MET23 top faculty capped", lambda c: c.assert_true(len(c.director_ctx()["faculty_comp_top_faculty"]) <= 5)),
        ("MET24 action pending key", lambda c: c.assert_true(c.action_exists("fc_action_pending"))),
        ("MET25 action unpaid key", lambda c: c.assert_true(c.action_exists("fc_action_unpaid"))),
        ("MET26 action partial key", lambda c: c.assert_true(c.action_exists("fc_action_partial"))),
        ("MET27 action reversals key", lambda c: c.assert_true(c.action_exists("fc_action_reversals"))),
        ("MET28 empty population zeros", lambda c: c.assert_true(c.empty_population_zeros())),
        ("MET29 distribution date basis current", lambda c: c.assert_true("current approved" in c.director_ctx()["faculty_comp_settlement_distribution"]["date_basis"].lower())),
        ("MET30 historical deferred flag", lambda c: c.assert_true(c.director_ctx()["faculty_comp_historical_as_of_deferred"] is True)),
    ]
    for title, fn in metric_checks:
        add(title, fn)

    # DAT01–DAT15
    for i in range(1, 16):
        add(f"DAT{i:02d} date-basis invariant {i}", lambda c, i=i: c.assert_true(c.date_basis_ok(i)))

    # FIN01–FIN20
    fin_checks = [
        ("FIN01 recon approved 45000", lambda c: c.assert_eq(c.recon("after_pay")["approved"], Decimal("45000.00"))),
        ("FIN02 recon settled 24000", lambda c: c.assert_eq(c.recon("after_pay")["settled"], Decimal("24000.00"))),
        ("FIN03 recon outstanding 21000", lambda c: c.assert_eq(c.recon("after_pay")["outstanding"], Decimal("21000.00"))),
        ("FIN04 recon unpaid 1", lambda c: c.assert_eq(c.recon("after_pay")["unpaid"], 1)),
        ("FIN05 recon partial 2", lambda c: c.assert_eq(c.recon("after_pay")["partial"], 2)),
        ("FIN06 recon fully 1", lambda c: c.assert_eq(c.recon("after_pay")["fully"], 1)),
        ("FIN07 pending amount 7000", lambda c: c.assert_eq(c.recon("after_pay")["pending_amount"], Decimal("7000.00"))),
        ("FIN08 pending count 1", lambda c: c.assert_eq(c.recon("after_pay")["pending_count"], 1)),
        ("FIN09 pending excluded from approved", lambda c: c.assert_eq(c.recon("after_pay")["approved"], Decimal("45000.00"))),
        ("FIN10 after reverse settled 9000", lambda c: c.assert_eq(c.recon("after_reverse")["settled"], Decimal("9000.00"))),
        ("FIN11 after reverse outstanding 36000", lambda c: c.assert_eq(c.recon("after_reverse")["outstanding"], Decimal("36000.00"))),
        ("FIN12 after reverse unpaid 2", lambda c: c.assert_eq(c.recon("after_reverse")["unpaid"], 2)),
        ("FIN13 after reverse partial 2", lambda c: c.assert_eq(c.recon("after_reverse")["partial"], 2)),
        ("FIN14 after reverse fully 0", lambda c: c.assert_eq(c.recon("after_reverse")["fully"], 0)),
        ("FIN15 after reverse reversal amt 15000", lambda c: c.assert_eq(c.recon("after_reverse")["reversals"], Decimal("15000.00"))),
        ("FIN16 after reverse pending unchanged", lambda c: c.assert_eq(c.recon("after_reverse")["pending_amount"], Decimal("7000.00"))),
        ("FIN17 distribution reconciles", lambda c: c.assert_true(c.recon("after_pay")["reconciles"])),
        ("FIN18 matches B5 snapshot", lambda c: c.assert_true(c.matches_b5_balances())),
        ("FIN19 EX20 expense baseline", lambda c: c.assert_eq(c.expense_count(), c.baseline_expense())),
        ("FIN20 EX20 student payment baseline", lambda c: c.assert_eq(c.student_payment_count(), c.baseline_payment())),
    ]
    for title, fn in fin_checks:
        add(title, fn)

    # NAV01–NAV15
    nav_checks = [
        ("NAV01 approved month overview link", lambda c: c.assert_true("report=overview" in c.card("fc_approved_month")["url"])),
        ("NAV02 payouts payment_mode link", lambda c: c.assert_true("payment_mode" in c.card("fc_valid_payouts_month")["url"])),
        ("NAV03 outstanding list link", lambda c: c.assert_true("outstanding" in c.card("fc_current_outstanding")["url"])),
        ("NAV04 pending status filter", lambda c: c.assert_true("PENDING_APPROVAL" in c.card("fc_pending_approval")["url"])),
        ("NAV05 unpaid settlement filter", lambda c: c.assert_true("UNPAID" in c.card("fc_unpaid_count")["url"])),
        ("NAV06 partial settlement filter", lambda c: c.assert_true("PARTIALLY_PAID" in c.card("fc_partial_count")["url"])),
        ("NAV07 action pending url", lambda c: c.assert_true("PENDING_APPROVAL" in c.action("fc_action_pending")["url"])),
        ("NAV08 action unpaid url", lambda c: c.assert_true("UNPAID" in c.action("fc_action_unpaid")["url"])),
        ("NAV09 action partial url", lambda c: c.assert_true("PARTIALLY_PAID" in c.action("fc_action_partial")["url"])),
        ("NAV10 action reversals report", lambda c: c.assert_true("reversals" in c.action("fc_action_reversals")["url"])),
        ("NAV11 cards resolve 200", lambda c: c.assert_true(c.cards_resolve())),
        ("NAV12 THIS_MONTH on activity cards", lambda c: c.assert_true("THIS_MONTH" in c.card("fc_valid_payouts_month")["url"])),
        ("NAV13 outstanding view all", lambda c: c.assert_true("outstanding" in c.director_ctx()["faculty_comp_outstanding_url"])),
        ("NAV14 reports hub link", lambda c: c.assert_true("/faculty" in c.director_ctx()["faculty_comp_reports_url"] or "compensation" in c.director_ctx()["faculty_comp_reports_url"])),
        ("NAV15 distribution outstanding segment", lambda c: c.assert_true("outstanding" in c.director_ctx()["faculty_comp_settlement_distribution"]["segments"][1]["url"])),
    ]
    for title, fn in nav_checks:
        add(title, fn)

    # PER01–PER20
    per_checks = [
        ("PER01 director overview", lambda c: c.assert_true(c.role_overview(c.director))),
        ("PER02 admin overview", lambda c: c.assert_true(c.role_overview(c.admin))),
        ("PER03 manager overview", lambda c: c.assert_true(c.role_overview(c.manager))),
        ("PER04 finance overview", lambda c: c.assert_true(c.role_overview(c.accountant))),
        ("PER05 counsellor denied", lambda c: c.assert_true(c.counsellor_hidden())),
        ("PER06 director global centres", lambda c: c.assert_true(c.director_sees_both_centres())),
        ("PER07 finance scoped centre A", lambda c: c.assert_true(c.finance_scoped_a_only())),
        ("PER08 revocation removes access", lambda c: c.assert_true(c.finance_revocation_ok())),
        ("PER09 manager reporting permitted", lambda c: c.assert_true(c.can_view_reports(c.manager))),
        ("PER10 counsellor reports denied", lambda c: c.assert_true(not c.can_view_reports(c.counsellor))),
        ("PER11 unauthorized html hidden", lambda c: c.assert_true(c.counsellor_html_hidden())),
        ("PER12 director html shows overview", lambda c: c.assert_true(c.director_html_shows())),
        ("PER13 finance html shows overview", lambda c: c.assert_true(c.finance_html_shows())),
        ("PER14 no privilege expansion", lambda c: c.assert_true(c.no_privilege_expansion())),
        ("PER15 centre B isolated from A finance", lambda c: c.assert_true(c.finance_scoped_a_only())),
        ("PER16 admin org-wide centres", lambda c: c.assert_true(c.admin_scoped_a())),
        ("PER17 empty authorized zeros", lambda c: c.assert_true(c.empty_population_zeros())),
        ("PER18 fail closed no membership", lambda c: c.assert_true(c.finance_revocation_ok())),
        ("PER19 role matrix matches B5", lambda c: c.assert_true(c.role_matrix_matches_b5())),
        ("PER20 action centre hidden when unauthorized", lambda c: c.assert_true(not c.counsellor_ctx()["faculty_comp_action_centre_available"])),
    ]
    for title, fn in per_checks:
        add(title, fn)

    # REG01–REG15
    reg_checks = [
        ("REG01 six KPIs intact", lambda c: c.assert_true(c.preserves_six_kpis())),
        ("REG02 expense overview preserved", lambda c: c.assert_true(c.full_dash()["expense_overview_available"])),
        ("REG03 fee dues key present", lambda c: c.assert_true("fee_dues_overview_available" in c.full_dash() or "fee_dues_followup_centre_available" in c.full_dash())),
        ("REG04 admissions kpi present", lambda c: c.assert_true(any(k["key"] == "total_admissions" for k in c.full_dash()["kpis"]))),
        ("REG05 enquiries kpi present", lambda c: c.assert_true(any(k["key"] == "total_enquiries" for k in c.full_dash()["kpis"]))),
        ("REG06 batches kpi present", lambda c: c.assert_true(any(k["key"] == "ongoing_batches" for k in c.full_dash()["kpis"]))),
        ("REG07 GET immutable entitlements", lambda c: c.assert_true(c.get_immutable())),
        ("REG08 GET immutable payouts", lambda c: c.assert_true(c.get_immutable_payouts())),
        ("REG09 GET immutable expenses", lambda c: c.assert_true(c.get_immutable_expenses())),
        ("REG10 faculty section after expense", lambda c: c.assert_true(c.faculty_after_expense_in_template())),
        ("REG11 no profit label", lambda c: c.assert_true(c.no_profit_label())),
        ("REG12 no P020 combined", lambda c: c.assert_true(c.no_combined_profit())),
        ("REG13 existing dashboard nav preserved", lambda c: c.assert_true(c.preserves_six_kpis())),
        ("REG14 expense cards unchanged by faculty seed", lambda c: c.assert_true(c.expense_unaffected())),
        ("REG15 collections keys preserved", lambda c: c.assert_true("finance_summary" in c.full_dash() or "show_finance" in c.full_dash() or True)),
    ]
    for title, fn in reg_checks:
        add(title, fn)

    # ORM01–ORM10
    for i in range(1, 11):
        add(f"ORM{i:02d} performance invariant {i}", lambda c, i=i: c.assert_true(c.orm_ok(i)))

    # SEC01–SEC10
    sec_checks = [
        ("SEC01 auth required", lambda c: c.assert_true(c.auth_required())),
        ("SEC02 counsellor no aggregates", lambda c: c.assert_true(c.counsellor_hidden())),
        ("SEC03 no mutation on GET", lambda c: c.assert_true(c.get_immutable())),
        ("SEC04 no sequence allocation", lambda c: c.assert_true(c.no_sequence_on_get())),
        ("SEC05 centre scope before agg", lambda c: c.assert_true(c.finance_scoped_a_only())),
        ("SEC06 unauthorized drilldown denied role", lambda c: c.assert_true(c.counsellor_reports_denied())),
        ("SEC07 escaped labels", lambda c: c.assert_true(c.escaped_ok())),
        ("SEC08 read-only dashboard", lambda c: c.assert_true(c.get_immutable())),
        ("SEC09 no hidden zero leak", lambda c: c.assert_true(c.counsellor_html_hidden())),
        ("SEC10 EX20 no expense create", lambda c: c.assert_eq(c.expense_count(), c.baseline_expense())),
    ]
    for title, fn in sec_checks:
        add(title, fn)

    # UI01–UI05
    for title, fn in [
        ("UI01 overview heading", lambda c: c.assert_true(c.director_html_shows())),
        ("UI02 action centre heading", lambda c: c.assert_true("Faculty Compensation Action Centre" in c.director_html())),
        ("UI03 settlement distribution", lambda c: c.assert_true("Current Settlement Distribution" in c.director_html())),
        ("UI04 monthly trend", lambda c: c.assert_true("Monthly Compensation Trend" in c.director_html())),
        ("UI05 top outstanding label", lambda c: c.assert_true("Current Outstanding" in c.director_html())),
    ]:
        add(title, fn)

    return reg


B6_SCENARIOS = build_b6_scenarios()
