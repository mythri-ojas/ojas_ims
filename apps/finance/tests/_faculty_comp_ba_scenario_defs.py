"""P019-BA consolidated faculty compensation acceptance scenario registry (≥300)."""

from __future__ import annotations


def build_ba_scenarios():
    reg: list[tuple[str, str, object]] = []
    seq = 0

    def add(title, fn):
        nonlocal seq
        seq += 1
        reg.append((f"BA-{seq:03d}", title, fn))

    # ARC 20 — architecture / evidence chain
    for i, title in enumerate(
        [
            "ARC B6A HEAD ancestor b4b29c8",
            "ARC B5A ancestor 47f1a9b",
            "ARC B4A ancestor b0516f7",
            "ARC B3A evidence dir",
            "ARC B2A evidence dir",
            "ARC B1A evidence dir",
            "ARC A architecture evidence",
            "ARC finance 0019 agreement migration",
            "ARC finance 0020 entitlement migration",
            "ARC finance 0021 approval migration",
            "ARC finance 0022 payout migration",
            "ARC no 0023 dashboard migration",
            "ARC reports module present",
            "ARC dashboard helper present",
            "ARC decision C68 present",
            "ARC decisions C69-C80 present",
            "ARC FC01 EX20 separation documented",
            "ARC D-P019-08 proofs deferred",
            "ARC historical as-of deferred flag",
            "ARC implementation plan BA after B6",
        ],
        start=1,
    ):
        add(title, lambda c, i=i: c.assert_true(c.arc_ok(i)))

    # CFG 25 — B1 agreements
    for i in range(1, 26):
        add(f"CFG agreement configuration {i}", lambda c, i=i: c.assert_true(c.cfg_ok(i)))

    # ENT 30 — B2 drafting
    for i in range(1, 31):
        add(f"ENT entitlement drafting {i}", lambda c, i=i: c.assert_true(c.ent_ok(i)))

    # APR 30 — B3 approval
    for i in range(1, 31):
        add(f"APR entitlement approval {i}", lambda c, i=i: c.assert_true(c.apr_ok(i)))

    # PAY 35 — B4 payouts
    for i in range(1, 36):
        add(f"PAY payouts and reversals {i}", lambda c, i=i: c.assert_true(c.pay_ok(i)))

    # RPT 35 — B5 reports
    for i in range(1, 36):
        add(f"RPT register and reports {i}", lambda c, i=i: c.assert_true(c.rpt_ok(i)))

    # DSH 30 — B6 dashboard
    for i in range(1, 31):
        add(f"DSH dashboard strip {i}", lambda c, i=i: c.assert_true(c.dsh_ok(i)))

    # FIN 25 — financial integrity / EX20
    for i in range(1, 26):
        add(f"FIN financial integrity {i}", lambda c, i=i: c.assert_true(c.fin_ok(i)))

    # SEC 25 — security / centre
    for i in range(1, 26):
        add(f"SEC security and centre {i}", lambda c, i=i: c.assert_true(c.sec_ok(i)))

    # ORM 15
    for i in range(1, 16):
        add(f"ORM performance {i}", lambda c, i=i: c.assert_true(c.orm_ok(i)))

    # MIG 15
    for i in range(1, 16):
        add(f"MIG migration compatibility {i}", lambda c, i=i: c.assert_true(c.mig_ok(i)))

    # E2E A–Y (25)
    for letter, title in [
        ("A", "Agreement create activate FIXED"),
        ("B", "PERCENT agreement configuration"),
        ("C", "Entitlement draft and submit FCE"),
        ("D", "Self-approval prevention"),
        ("E", "Approve entitlement"),
        ("F", "Reject and reopen"),
        ("G", "Cancel approved unpaid"),
        ("H", "Partial payout"),
        ("I", "Full payout"),
        ("J", "Overpayment blocked"),
        ("K", "Director payout reversal"),
        ("L", "Mandatory financial A–D reconciliation"),
        ("M", "Pending excluded from obligations"),
        ("N", "Cross-month payout vs reversal dates"),
        ("O", "Faculty reports overview"),
        ("P", "Outstanding register"),
        ("Q", "Batch contribution not profit"),
        ("R", "Dashboard strip reconciliation"),
        ("S", "Settlement distribution"),
        ("T", "Unauthorized role denial"),
        ("U", "Centre isolation and revocation"),
        ("V", "EX20 expense untouched"),
        ("W", "Student Payment untouched by FC GET"),
        ("X", "Existing expense dashboard preserved"),
        ("Y", "Schema freeze at finance.0022"),
    ]:
        add(f"E2E {letter}: {title}", lambda c, letter=letter: c.assert_true(c.e2e_ok(letter)))

    return reg


BA_SCENARIOS = build_ba_scenarios()
