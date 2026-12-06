"""P018-BA consolidated acceptance scenario registry (≥300)."""

from __future__ import annotations


def build_ba_scenarios():
    reg: list[tuple[str, str, object]] = []
    seq = 0

    def add(title, fn):
        nonlocal seq
        seq += 1
        reg.append((f"BA-{seq:03d}", title, fn))

    # ARC 15
    for i, title in enumerate(
        [
            "ARC B7A HEAD ancestor",
            "ARC B6A ancestor",
            "ARC B5A ancestor",
            "ARC B4A ancestor",
            "ARC B3A ancestor",
            "ARC B2A ancestor",
            "ARC CF complete evidence",
            "ARC B1A evidence",
            "ARC A architecture evidence",
            "ARC finance migration 0018 present",
            "ARC finance migration 0019 faculty compensation",
            "ARC expense_reports module",
            "ARC expense_dashboard module",
            "ARC recurring_expenses module",
            "ARC decision log C49-C66 present",
        ],
        start=1,
    ):
        add(title, lambda c, i=i: c.assert_true(c.arc_ok(i)))

    # CTR 25
    for i in range(1, 26):
        add(f"CTR centre foundation {i}", lambda c, i=i: c.assert_true(c.ctr_ok(i)))

    # CAT 15
    for i in range(1, 16):
        add(f"CAT expense category {i}", lambda c, i=i: c.assert_true(c.cat_ok(i)))

    # EXP 25
    for i in range(1, 26):
        add(f"EXP expense creation {i}", lambda c, i=i: c.assert_true(c.exp_ok(i)))

    # ATT 20
    for i in range(1, 21):
        add(f"ATT supporting documents {i}", lambda c, i=i: c.assert_true(c.att_ok(i)))

    # APR 25
    for i in range(1, 26):
        add(f"APR approval lifecycle {i}", lambda c, i=i: c.assert_true(c.apr_ok(i)))

    # PAY 35
    for i in range(1, 36):
        add(f"PAY payments and reversals {i}", lambda c, i=i: c.assert_true(c.pay_ok(i)))

    # REC 30
    for i in range(1, 31):
        add(f"REC recurring expenses {i}", lambda c, i=i: c.assert_true(c.rec_ok(i)))

    # RPT 30
    for i in range(1, 31):
        add(f"RPT reports reconciliation {i}", lambda c, i=i: c.assert_true(c.rpt_ok(i)))

    # DSH 25
    for i in range(1, 26):
        add(f"DSH dashboard integration {i}", lambda c, i=i: c.assert_true(c.dsh_ok(i)))

    # SEC 25
    for i in range(1, 26):
        add(f"SEC security {i}", lambda c, i=i: c.assert_true(c.sec_ok(i)))

    # ORM 15
    for i in range(1, 16):
        add(f"ORM performance {i}", lambda c, i=i: c.assert_true(c.orm_ok(i)))

    # MIG 15
    for i in range(1, 16):
        add(f"MIG migration compatibility {i}", lambda c, i=i: c.assert_true(c.mig_ok(i)))

    # E2E A–Y (25)
    for letter, title in [
        ("A", "Centre creation and membership"),
        ("B", "Membership revocation"),
        ("C", "Expense category lifecycle"),
        ("D", "Draft expense creation"),
        ("E", "Supporting document validation"),
        ("F", "Missing invoice reason"),
        ("G", "Submission and approval"),
        ("H", "Self-approval prevention"),
        ("I", "Rejection and correction"),
        ("J", "Full vendor settlement"),
        ("K", "Partial vendor settlement"),
        ("L", "Overpayment prevention"),
        ("M", "Payment reversal"),
        ("N", "Historical ORG_ALREADY_PAID recognition"),
        ("O", "Employee reimbursement"),
        ("P", "Recurring fixed expense"),
        ("Q", "Recurring variable estimate exclusion"),
        ("R", "Recurring duplicate prevention"),
        ("S", "Recurring pause resume skip helpers"),
        ("T", "Financial report reconciliation"),
        ("U", "Cross-month reversal reporting"),
        ("V", "Dashboard and report reconciliation"),
        ("W", "Cross-centre security"),
        ("X", "Existing student finance compatibility"),
        ("Y", "Fresh and upgrade migration graph"),
    ]:
        add(f"E2E {letter}: {title}", lambda c, letter=letter: c.assert_true(c.e2e_ok(letter)))

    return reg


BA_SCENARIOS = build_ba_scenarios()
