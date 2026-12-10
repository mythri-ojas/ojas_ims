# Official Payment Receipt Specification (P016-A)

**Status:** **P016 development ACCEPTED (B1–B4A)**. Automatic ISSUED→VOID inside Director payment reversal (also exercised under P017 reconciliation / B2A with synthetic VOID_READY). Live MOT cutover still gated. P017-B2A does not enable live issuance.
**Confirmed numbering (C31):** `MOT` + integer; first **MOT20270**; never reset; no OV-002.
**External collision verification:** **Pending**. Synthetic issuance for tests only.
**PDF:** `reportlab==5.1.3` + embeddable FreeSans TTFs under `static/fonts/pdf/`.
**Related open:** Statutory registered-office/CIN verification; external cutover; PostgreSQL concurrency; UAT/deploy.

### P016-B2 implementation (cutover-gated)

| Topic | Actual |
| --- | --- |
| Hook point | `record_payment` after `payment.save()`, same TX when `receipt_issuance_is_active()` |
| Initial / conversion | Via `create_admission_with_optional_payment` → `record_payment` |
| Snapshot | `build_issuance_snapshot_for_payment` |
| Lock order | Admission → Payment → ReceiptSequence → Receipt |
| Idempotency | Existing payment key returns same Payment; no new MOT; no historical backfill |
| Failure | Receipt failure rolls back payment (and admission create when in that TX) |
| Cutover | Settings: ENABLED + (live: EXTERNAL_VERIFIED + VOID_READY) or SYNTHETIC_ALLOWED |
| Pre-B4 safety | Temporary reverse block when ISSUED receipt exists |
| Audit | Receipt row is durable issuance record |
| Live MOT | Still forbidden until external register + B4 |

---

## 1. Business requirements (Release 1)

| Need | Requirement |
| --- | --- |
| Official fee receipt | Issue an official MOT-prefixed fee receipt for eligible posted payments |
| Distinct identifiers | Keep internal `payment_number` (`PAY-YYYY-####`) separate from official `receipt_number` |
| One original per payment | At most one original official receipt per eligible payment |
| Reprints | Copies reuse the same receipt number; labelled COPY/REPRINT |
| History | Issued receipts remain auditable after fee changes, batch transfers, and payment reversal |
| Reversal | Reversal of a payment must not delete or renumber its receipt; void handling requires approved policy |
| No fake tax invoice | Do not present the fee receipt as a GST tax invoice until B11 is confirmed |
| No invented legal data | Do not invent registered office, GSTIN, CIN, PAN, phone, or signature assets |
| Branding | Use existing logo `static/images/branding/mythri-ojas-logo.jpg`; company name Mythri Ojas Technologies Private Limited; centre spelling **Anantapuramu** (task/B1 — confirm against any alternate spelling still listed as open) |

---

## 2. Existing architecture review (as of P015-B4A)

### 2.1 Checkpoint

| Item | Actual |
| --- | --- |
| Branch | `feature_1` |
| HEAD | `c202d482c83895970769f75fe7bc42a1e674597b` |
| Message | `feat(finance): implement controlled payment reversal and complete finance acceptance` |
| P015 acceptance | Implementation complete (C26–C30); **not** production-ready |
| Last verified suite | **251 passed**, 0 failed, 0 skipped (`config.settings.test`) |
| Finance migrations | `0001_initial` … `0004_payment_reversal_metadata` |
| Working tree at P016-A start | Clean |

### 2.2 Live finance surfaces

| Component | Location | Receipt relevance |
| --- | --- | --- |
| `finance.Payment` | `apps/finance/models.py` | Source of truth for amount, mode, date, status, `batch_at_payment`, collector, reversal metadata |
| `record_payment` | `apps/finance/services.py` | Integration point for issuance after successful post |
| `reverse_payment` | same | Integration point for void / no-issue rules |
| Fee-change (C29) | `FeeChangeRequest` + services | Must not rewrite already-issued receipt snapshots |
| Balances | `net_paid`, `outstanding_balance`, `admission_financial_summary` | Snapshot values at issuance time |
| Permissions | `common/permissions.py` | Collect / view / reverse / fee-change — receipt matrix must not broaden reverse authority |
| Admin | `PaymentAdmin` | No add/delete; readonly financial facts |
| Dashboard | `apps/core/dashboard.py` | Collections KPIs unrelated to MOT issuance |
| `certificates` app | Empty models | **Not** a receipt home — P13 places receipts in `finance` |
| Prototype | `docs/reference/frontend_v2/` | Client `MOT` sequence after 1463; print CSS; **not** source of truth |

### 2.3 Suitable home for receipts

**Propose** `finance.Receipt` (1:1 with eligible `Payment`) inside the existing `finance` app.  
Do **not** create a new Django app or reuse the empty `certificates` app.

### 2.4 Identifier relationship

```text
Admission  ADM-YYYY-####
    └── Payment  PAY-YYYY-####   (internal, immutable, already live)
            └── Receipt  MOT…   (official, unique, proposed; 0..1 original)
```

- Payment identifiers are never reused for receipts.
- Receipt numbers are never reused for payments or for other receipts.
- Reprint / download does not allocate a new MOT number.

---

## 3. Existing approved vs open receipt decisions

### 3.1 Already confirmed (adjacent, not receipt numbering)

| ID | Relevance |
| --- | --- |
| C26–C30 | Payments, snapshots, fee-change, reversal — receipt must integrate without rewriting them |
| P13 | Payments/receipts belong in `finance` |
| B14 | Official logo path present |
| C30 readiness notes | Preserve payment identity; reverse ≠ refund; void policy still open |

### 3.2 Open / absent (block implementation)

| ID | Status |
| --- | --- |
| **B6** | MOT start number and reset rules **unconfirmed** |
| **OV-001** | Labels **not** in `DECISION_LOG.md` — examples only: `MOT1464`, `MOT1465` |
| **OV-002** | Labels **not** in `DECISION_LOG.md` — examples only: `MOT26RP1136`, `MOT26RM1235` |
| **B11** | GSTIN / tax / legal lines open — blocks tax-invoice claims |
| Institute contact block | Phone, email, address lines beyond centre name spelling — not approved for inventing |
| Signatory asset | Wet/digital signature image — not present; do not invent |
| Legacy backfill | Whether historical POSTED payments get MOT numbers — not decided |

**Do not infer** the meaning of `RP` / `RM` / year digits in OV-002 examples. Treat them as format samples for architecture alternatives only.

---

## 4. Receipt numbering alternatives (analysis only)

### 4.1 Option A — Sequential MOT (prototype-aligned samples)

**Examples (illustrative only):** `MOT1464`, `MOT1465`

| Aspect | Analysis |
| --- | --- |
| Prefix | Literal `MOT` (Mythri Ojas Technologies — common operational reading; **not** a confirmed legal acronym decision) |
| Year component | None visible |
| Additional codes | None |
| Sequence | Decimal integer after prefix; prototype continued past **1463** |
| Starting sequence | **Unknown** — B6 open; do not assume `1464` is next in production |
| Scope | Appears institute-wide single sequence (hypothesis) |
| Annual / FY reset | No evidence of reset in prototype |
| Centre / branch | Not encoded |
| Course | Not encoded |
| Collision prevention | Requires global unique `receipt_number` + locked sequence allocator |
| Manual migration | Existing paper MOT numbers must be reserved or imported without reuse |
| Exhaustion | Practical with unbounded integer; store as CharField with unique index |
| Concurrency | Dedicated sequence row + `select_for_update` / DB unique + retry |

**Pros:** Matches prototype and OV-001 samples; simple ops; easy staff recognition.  
**Cons:** Opaque; no year/centre encoding; migrating past paper stock requires an approved start value.

### 4.2 Option B — Structured MOT identifier

**Examples (illustrative only):** `MOT26RP1136`, `MOT26RM1235`

| Aspect | Analysis |
| --- | --- |
| Prefix | `MOT` |
| Possible year | Two digits `26` **might** mean calendar 2026 — **unconfirmed** |
| Possible codes | `RP` / `RM` **unknown** (do not invent: receipt/payment, mode, location, etc.) |
| Sequence | Trailing digits — length and padding unconfirmed |
| Starting sequence | Unknown per segment |
| Scope | Could be per-year, per-code, or global — **unknown** |
| Reset | Possibly annual if year is embedded — **unconfirmed** |
| Centre / course | Not proven from examples alone |
| Collision prevention | Unique full string + sequence table keyed by (year, code?) once semantics approved |
| Manual migration | Harder without decoding historical paper formats |
| Exhaustion | Depends on digit width |
| Concurrency | Per-bucket locked counters |

**Pros:** Richer audit encoding **if** business defines each segment.  
**Cons:** Cannot implement safely until OV-002 semantics and reset rules are approved; risk of inventing wrong meaning.

### 4.3 Approved numbering strategy (C31)

**Option A confirmed:** `MOT` + continuing positive integer; next allocate **20270** → `MOT20270`; never reset; single org-wide sequence; OV-002 not used in R1.

**Live in P016-B1:** `finance.ReceiptSequence` key `MOT`, `create_official_receipt` (not hooked to `record_payment`). External paper/register collision check remains **pending**.

---

## 5. Proposed Receipt data model (do not create yet)

### 5.1 Entity

`finance.Receipt` — one original official receipt per payment (when issued).

### 5.2 Recommended fields

| Field | Purpose | Notes |
| --- | --- | --- |
| `id` | Surrogate PK | |
| `receipt_number` | Official MOT id | Unique, immutable after issue |
| `payment` | FK `Payment` `PROTECT`, **OneToOne** | Prevents duplicate originals |
| `status` | `ISSUED` / `VOID` | Terminal void with metadata |
| `issued_at` | Issuance timestamp | Server clock / app TZ |
| `issued_by` | FK User `PROTECT` null | Actor or null only if approved system issuance |
| `template_version` | CharField | e.g. `receipt-v1` |
| **Snapshots (Char/Decimal/Date as needed)** | Freeze print content | See §7 |
| `student_name_snapshot` | | From admission at issue |
| `admission_number_snapshot` | | |
| `course_name_snapshot` | | |
| `batch_number_snapshot` | Prefer **payment-time** batch number when known; else explicit “Unallocated / Unknown” — **never invent** |
| `standard_fee_snapshot` | Nullable | Admission or course value at issue — document source when implementing |
| `agreed_fee_snapshot` | | Admission `agreed_fee` at issue |
| `previous_valid_paid_snapshot` | | Valid POSTED total **before** this payment |
| `payment_amount_snapshot` | | Equals payment.amount |
| `total_valid_paid_snapshot` | | Valid POSTED total **including** this payment at issue |
| `outstanding_snapshot` | | Agreed − total_valid_paid at issue |
| `payment_mode_snapshot` | | |
| `external_reference_snapshot` | | |
| `payment_date_snapshot` | | Business payment date |
| `payment_number_snapshot` | | Traceability |
| `voided_at` / `voided_by` / `void_reason` | Void metadata | Required when VOID |
| `created_at` / `updated_at` | | |

### 5.3 Fields to avoid (R1)

- Full company legal block copies beyond approved short centre lines (until legal pack approved).
- GST/tax lines (B11 open).
- Signature image blobs unless an approved asset is supplied.
- Live FKs used as the only display source for student/course/batch on the printed face (snapshots required).

### 5.4 Constraints (proposed)

- Unique `receipt_number`.
- OneToOne `payment`.
- CheckConstraint: ISSUED ⇒ void fields empty; VOID ⇒ actor, timestamp, non-empty reason.
- No staff delete; no ordinary update of snapshots or number after issue.
- Application `save()` freeze similar to Payment / FeeChangeRequest; DB immutability remains **B19 / P021**.

### 5.5 Sequence support model (proposed)

`finance.ReceiptNumberSequence` (name illustrative): locked counter row(s) for Option A (single row) or Option B buckets (once defined).  
**Do not** use unprotected `COUNT(*)+1` or `MAX()+1`.

---

## 6. Receipt issuance policy

### 6.1 Options

| Option | Description |
| --- | --- |
| **A** | Allocate MOT + create Receipt **inside** the same `transaction.atomic` as successful `record_payment` |
| **B** | Durable post-payment job / recoverable step after commit (outbox / retryable issuer) |
| **C** | Authorized manual “Issue receipt” after payment is POSTED |

### 6.2 Comparison

| Criterion | A | B | C |
| --- | --- | --- | --- |
| Financial consistency | Strongest same-TX | Eventual until issuer runs | Manual gap risk |
| Failure handling | Payment rolls back if receipt fails | Payment kept; issuer retries | Ops must remember |
| Number allocation | Same TX as payment | Separate TX; must be idempotent | On demand |
| Duplicate prevention | OneToOne + idempotency | Needs durable keys | UI + OneToOne |
| Payment rollback | Receipt never orphans | Orphans avoided by linking payment_id | N/A |
| UX | Immediate “print receipt” | Brief delay / retry UX | Extra click |
| Ops recovery | Rare | Required runbook | Required |
| Audit | Issued_by = collector | Issued_by = system/worker or collector | Explicit issuer |

### 6.3 Recommendation (PROPOSED)

**Release 1 recommend Option A** for new collections once B6 is approved:

- One original receipt per successful POSTED payment in the same atomic transaction as `record_payment` (and the payment half of atomic admission+initial payment).
- **Separate** PDF/HTML rendering from allocation: a render failure must **not** allocate a second number; reprint uses the existing Receipt row.
- Keep Option C available later only for **legacy** POSTED payments that have no receipt (manual backfill under Director/Admin — see §11), not as the default for new money.

Option B is preferred only if product insists payments must succeed even when the sequence table is unavailable; that needs an explicit outbox design before B2.

**Issuance vs PDF:** Record issuance ≠ PDF bytes. Store the Receipt row first; generate PDF on demand or cache optionally in a later stage.

---

## 7. Eligible payment rules (PROPOSED)

| Rule | Proposal |
| --- | --- |
| POSTED | Eligible for original issuance |
| REVERSED | Not eligible for **new** original issuance |
| Initial + installment | Same Receipt architecture |
| No payment | No payment receipt |
| Zero-value | Prohibited (already blocked by Payment ≥ 0.01) |
| Duplicate original | Blocked by OneToOne |
| Historical POSTED without receipt | **Do not** auto-issue in migrations |

If payment is reversed **before** any receipt exists: no receipt row; no MOT consumed (if issuance is same-TX as payment, reverse only applies to already-posted payments that may already have receipts — see §9).

---

## 8. Historical snapshot policy

At issuance, copy display/financial facts onto the Receipt. Afterwards:

| Later change | Effect on issued receipt |
| --- | --- |
| Student name edit | None |
| Course rename | None |
| Batch transfer | None (batch snapshot stays payment-time / issue-time value) |
| Course standard fee change | None |
| Approved agreed fee change (C29) | None |
| Later installment | None (totals on old receipt stay as-of issuance) |
| Payment reversal (C30) | Snapshot amounts stay; status may become VOID per §9 |
| Branding / template CSS change | Old `template_version` retained; new issues use new version |

Distinguish:

- **Immutable receipt face** (snapshots + MOT + issued_at)
- **Current admission financial panel** (live `net_paid` / outstanding)

Unknown historical `batch_at_payment` → snapshot must show an explicit unknown/unallocated label — **never backfill** from current batch.

---

## 9. Lifecycle, reversal, and void (PROPOSED)

### 9.1 Lifecycle

```text
(none) → ISSUED → VOID
```

No VOID → ISSUED restore. No deletion. No number reuse.

### 9.2 When payment is reversed

| Action | Proposal |
| --- | --- |
| Preserve receipt row | Yes |
| Preserve MOT number | Yes |
| Preserve financial snapshots | Yes |
| Mark VOID | Yes, with reason / actor / timestamp |
| Atomic with `reverse_payment` | **Recommended** so ISSUED cannot linger on REVERSED payment |
| Reverse before issuance | N/A if Option A same-TX; if legacy unpaid receipt, reverse alone leaves no void work |
| Void alone | Must **not** change admission balances (balances follow Payment status only) |
| Refund | Separate future workflow — void ≠ refund |

### 9.3 Open decision

Whether void reason must equal / include payment `reversal_reason`, and whether only Director may void (aligned with C30) — see open decisions list.

---

## 10. Reprint / download policy (PROPOSED)

| Rule | Proposal |
| --- | --- |
| Number | Unchanged |
| Financial face | Unchanged snapshots |
| Label | COPY or REPRINT on secondary outputs |
| VOID | Always show VOID banner/status |
| Auth | Same as view/print roles (matrix §11) |
| Audit | Log reprint/download events if lightweight audit is approved; otherwise document as deferred with Payment/Receipt row as durable record |
| PDF fail | Retry render only — no new MOT |

---

## 11. Proposed permission matrix (PROPOSED — no new roles)

Uses existing roles. Does **not** broaden C30 reverse authority or C29 fee approval.

| Action | Director | Admin | Manager | Finance | Counsellor | Others |
| --- | --- | --- | --- | --- | --- | --- |
| Auto-issue with collect (if Option A) | Via collect | Via collect | — | Via collect | — | — |
| View receipt (admission payment viewers) | Y | Y | Y | Y | Y | Per `PAYMENT_VIEW_ROLES` |
| Print / PDF download | Y | Y | Y | Y | Y | Same as view unless restricted |
| Reprint | Y | Y | Y | Y | Y | Same as print |
| Receipt history on admission | Y | Y | Y | Y | Y | View roles |
| Manual legacy issue | Y | Y? | N | N | N | **Needs approval** |
| Void (with reverse) | Y (C30) | N | N | N | N | Align with reverse |
| Standalone void without reverse | N (proposed) | N | N | N | N | Avoid balance/receipt drift |
| Sequence configuration (start value) | Superuser / Director ops | — | — | — | — | Migration/settings — **B6 approval** |

Hidden UI is not authorization; every endpoint needs `role_required` + object scope (payment/admission).

---

## 12. Design specification (PROPOSED layout)

### 12.1 Surfaces

- Authenticated browser HTML receipt view
- Print stylesheet (A4 primary; A5 only if approved)
- On-demand PDF download (stage B3)
- Mobile-readable single column

### 12.2 Brand

- Logo: `static/images/branding/mythri-ojas-logo.jpg`
- Company: Mythri Ojas Technologies Private Limited
- Centre: Anantapuramu (confirm B1 spelling)
- Colours/typography: existing OjasIMS tokens (Midnight Navy / Ocean Teal / Plus Jakarta Sans & body stack already in app)

### 12.3 Content blocks

| Block | Source |
| --- | --- |
| Logo + company | Branding |
| Centre / contact | **Only verified approved lines** |
| Receipt number + status | Receipt |
| Receipt / payment dates | Snapshots |
| Admission #, Payment # | Snapshots |
| Student, course, batch | Snapshots |
| Agreed fee, previous paid, this payment, total paid, outstanding | Snapshots |
| Amount in words | Derived at render from snapshot amount (INR) |
| Mode + UTR/ref | Snapshots |
| Received by | issued_by / collected_by display name at issue |
| Signatory | Placeholder line until approved asset/text |
| VOID / COPY banners | Status / reprint mode |

### 12.4 Requires business approval before print go-live

- Full postal address, phones, emails
- GSTIN / CIN / PAN / tax wording (B11)
- Authorized signatory name/title/image
- Whether A5 is required
- Whether “Fee Receipt” header vs any tax-invoice wording

**Do not** label as GST tax invoice without B11.

---

## 13. PDF generation architecture (recommendation only)

### 13.1 Current dependencies

Pinned stack (`requirements/base.txt`): Django 5.2, Gunicorn, WhiteNoise, psycopg — **no** WeasyPrint/ReportLab/xhtml2pdf today.

### 13.2 Options

| Approach | Pros | Cons |
| --- | --- | --- |
| HTML + `@media print` | Zero new deps; matches prototype; fast B3 | User print-to-PDF varies; weaker guaranteed layout |
| WeasyPrint | Good HTML/CSS fidelity | Native deps painful on some hosts/Render |
| ReportLab / pure Python | Controllable layout | Higher maintenance; custom drawing |
| External render service | Offload | Cost, PII egress, ops |

### 13.3 Recommendation (PROPOSED)

1. **B3 first:** Authenticated HTML receipt + print CSS (A4).  
2. **PDF:** Prefer a pure-Python library **only after** packaging is approved for Render — evaluate ReportLab or a maintained HTML-to-PDF wheel without system Cairo if WeasyPrint is rejected.  
3. Generate PDF **on demand** from immutable Receipt snapshots (reproducible). Optional file storage later; not required for R1 if streaming response is enough.  
4. Security: login + role + object permission; `Content-Disposition` attachment; no public unguessable-only URLs without auth.

**Do not install packages in P016-A.**

---

## 14. Sequence concurrency strategy (PROPOSED)

1. `ReceiptNumberSequence` row(s) locked with `select_for_update(of=("self",))` inside `transaction.atomic`.  
2. Format number → insert Receipt → unique constraint as final guard.  
3. On `IntegrityError`, retry bounded times (same pattern as `PAY-` / `ADM-` allocators).  
4. Idempotency: OneToOne on `payment_id`; callers pass payment PK only.  
5. Initialize start value via approved migration/data migration **after B6** — not guessed.  
6. **SQLite:** locking coarser; tests prove logic only.  
7. **PostgreSQL:** mandatory production concurrency verification before go-live (same class as payment numbers).

Never allocate MOT during PDF render.

---

## 15. Legacy payments without receipts

| Approach | Proposal |
| --- | --- |
| Auto-backfill on migrate | **Forbidden** |
| Invent issued_at / issued_by | **Forbidden** |
| Leave POSTED without receipt | Default until ops decides |
| Controlled legacy issue | Optional Director/Admin tool in a later slice: issue from current snapshots with explicit “legacy issuance” reason and today’s issued_at — **requires approval** |
| Paper MOT already issued | Import/reserve numbers to avoid collision — **requires inventory from business** |

---

## 16. Migration strategy (PROPOSED — do not apply in P016-A)

Additive only under `finance`:

1. `ReceiptNumberSequence` (+ seed **after** B6 start approved).  
2. `Receipt` table + constraints + OneToOne Payment.  
3. No changes to existing Payment amounts/status.  
4. No backfill of Receipt rows.  
5. Preserve FeeChangeRequest, reversal metadata, `batch_at_payment`.  
6. Verify fresh migrate + upgrade from `c202d48`.

---

## 17. Security requirements

| Control | Requirement |
| --- | --- |
| Access | Login + role + admission/payment scope |
| IDOR | Lookup by PK/receipt_number always scoped |
| Number manipulation | Client cannot supply MOT or force issue |
| Print/download | Same auth as view |
| Deletion | Disabled in admin/services |
| Mutation | Freeze number, snapshots, terminal void metadata |
| PDF | Authz streaming; no world-readable media |
| PII | Minimize; list only needed columns |
| Reversal | Void linked in same authorized reverse path |
| B19 | Document raw SQL / `QuerySet.update` bypass; harden under P021 |

---

## 18. Testing strategy (for later implementation stages)

- Eligibility POSTED vs REVERSED  
- Initial + installment issuance  
- Unique MOT; sequence init; exhaustion padding  
- Duplicate / idempotent issue  
- Concurrent issue (PostgreSQL separately)  
- Snapshot freeze vs name/fee/batch/later pay/reverse  
- Void with reverse; no number reuse  
- Permissions / CSRF / IDOR  
- Print COPY label; PDF render failure does not double-allocate  
- INR format; amount in words  
- Migration upgrade preservation  
- Full existing finance regression (251+ baseline grows)

**No application tests in P016-A.**

---

## 19. Implementation roadmap

| Stage | Scope | Status |
| --- | --- | --- |
| **P016-B1 / B1A** | `Receipt` + sequence, MOT20270 allocator, admin freeze | **Accepted** |
| **P016-B2 / B2A** | Cutover-gated auto-issue in `record_payment`; reverse guard; history MOT column | **Accepted** (live cutover still gated) |
| **P016-B3 / B3A** | A5 HTML/print; ReportLab PDF; amount in words; detail/print/download | **COMPLETE / ACCEPTED** (`3148db6`) |
| **P016-B4** | Automatic VOID on reverse | **COMPLETE** |
| **P016-B4A** | Acceptance checkpoint | **ACCEPTED** |

### P016-B3 implementation (actual)

| Topic | Actual |
| --- | --- |
| Detail / print / PDF | `receipt_detail`, `receipt_print`, `receipt_pdf` under `/finance/receipts/<pk>/` |
| Shared context | `apps/finance/receipt_presentation.py` |
| PDF engine | ReportLab **5.1.3** + FreeSans TTFs (`static/fonts/pdf/`) |
| FreeSans provenance | GNU FreeFont TTF **20120503** (`ftp.gnu.org`); GPL-3 COPYING + project Font Exception for PDF embedding; see `static/fonts/pdf/README.md` |
| Branding | `common/receipt_branding.py` frozen `receipt-v1` (C32); company/centre still snapshotted on Receipt |
| Historical branding gap | Address/phone/email/website are **not** Receipt columns; reprints of `receipt-v1` use frozen v1 config. Future contact changes require a new template version. Sufficient for R1 approved face; not full issuance-time asset archival. |
| Money helpers | `common.money.format_inr` (Indian grouping) + `amount_in_words` |
| Reprint | Same MOT; Student Copy · Authorized copy (no first-delivery tracking) |
| VOID face | HTML watermark + PDF watermark; auto-VOID via B4 |
| Schema | No new migration |

### P016-B4 implementation (actual)

| Topic | Actual |
| --- | --- |
| Service | `void_official_receipt` (internal; requires `authorized_reversal_context=True`) |
| Integration | Inside `reverse_payment` after payment marked REVERSED, same `transaction.atomic()` |
| Lock order | Admission → Payment → Receipt (no `ReceiptSequence` lock) |
| Immutability | `Receipt.save` allows ISSUED→VOID only when `_allow_official_void_transition` is set; snapshots frozen |
| Metadata | Same actor/reason/timestamp for payment reversal and receipt VOID |
| Sequence | Never increments, decrements, resets, or reuses MOT numbers |
| Guard replaced | P016-B2 temporary ISSUED reverse block removed |
| UI | Reverse form shows MOT + VOID warning + financial preview; payment history shows VOID |
| PDF | `MOT####-VOID.pdf`; evidence under `docs/verification/p016-b4/` |
| Schema | **No migration** — reuse existing void_* fields |
| Activation | Issuance remains disabled by default; `RECEIPT_VOID_INTEGRATION_READY` default **True** after B4A (does not enable live MOT alone) |

**Transaction rule:** Never commit REVERSED+ISSUED or POSTED+VOID for receipt-bearing payments. Inconsistent states block reversal.

**Lock order (reversal):** Admission → Payment → Receipt (no ReceiptSequence lock).

**Operational limitation:** Previously downloaded ISSUED PDFs / printed paper copies cannot be remotely recalled; OjasIMS remains the authoritative current status.

**Remaining before production use:** external MOT register clearance; ENABLED + EXTERNAL_VERIFIED for live cutover; statutory registered-office/CIN verification; PostgreSQL concurrency; UAT/deploy.

---

## 20. Open business decisions (require explicit approval)

| ID | Decision needed |
| --- | --- |
| **B6** | Next MOT start value; reset policy (never / calendar / FY) |
| **OV-001** | Confirm Option A format and whether prototype “after 1463” applies to production |
| **OV-002** | Confirm or reject structured format; define each segment if accepted |
| **P016-ISSUE** | Issuance Option A vs B vs C for new payments |
| **P016-VOID** | Atomic void with reverse; void roles; reason rules |
| **P016-LEGACY** | Leave historical POSTED without MOT vs controlled backfill |
| **P016-PAPER** | Inventory of already-issued paper MOT numbers to reserve |
| **B11** | GSTIN/tax lines — fee receipt only vs tax invoice |
| **P016-CONTACT** | Approved address/phone/email lines for the face |
| **P016-SIGN** | Signatory text/image |
| **P016-A5** | Whether A5 is required |
| **P016-AUDIT-PRINT** | Whether each print/download needs a separate audit row |
| **P016-PDF-LIB** | Approve HTML-print-only vs add PDF dependency for Render |
| **B1** | Centre spelling confirmation for printed face |

Until these are Confirmed in `DECISION_LOG.md`, **do not start P016-B1**.

---

## 21. Document control

| Version | Date | Notes |
| --- | --- | --- |
| P016-A | 2 December 2026 | Architecture only; recommendations PROPOSED |
| P016-B1A | 2 December 2026 | Foundation + MOT numbering accepted |
| P016-B2A | 2 December 2026 | Auto-issue acceptance; external register still pending; B3 not started |
| P016-B3 | 2 December 2026 | A5 HTML/print + ReportLab PDF COMPLETE; C32 contact block; ₹ verified in PDF |
| P016-B3A | 2 December 2026 | Acceptance of existing checkpoint `3148db6`; FreeSans provenance documented; scenarios A–R |
