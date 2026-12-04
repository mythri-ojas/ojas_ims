"""P017-B1 Fee Dues outstanding workspace tests (scenarios A–X)."""

from decimal import Decimal

from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import User
from apps.admissions.models import Admission
from apps.admissions.services import save_new_admission
from apps.admissions.tests.test_admission_management import make_batch_for_course
from apps.enquiries.tests.factories import make_course, make_user
from apps.finance.fee_dues import (
    aggregate_pending_summary,
    apply_fee_dues_sort,
    cancelled_with_outstanding_queryset,
    integrity_exception_queryset,
    pending_fee_base_queryset,
)
from common.choices import BatchStatus
from apps.finance.models import Payment, Receipt
from apps.finance.services import (
    admission_financial_summary,
    approve_fee_change_request,
    create_fee_change_request,
    net_paid,
    outstanding_balance,
    payment_status_for,
    record_payment,
    reverse_payment,
)
from apps.finance.tests.test_payment_core import make_admission
from common.choices import (
    AdmissionPaymentStatus,
    AdmissionStatus,
    PaymentMode,
    PaymentStatus,
    ReceiptStatus,
)


def _receipt_ready(**extra):
    opts = {
        "RECEIPT_ISSUANCE_ENABLED": True,
        "RECEIPT_VOID_INTEGRATION_READY": True,
        "RECEIPT_SYNTHETIC_ISSUANCE_ALLOWED": True,
        "RECEIPT_EXTERNAL_REGISTER_VERIFIED": False,
    }
    opts.update(extra)
    return override_settings(**opts)


class FeeDuesWorkspaceTests(TestCase):
    def setUp(self):
        self.admin = make_user(username="fd_admin", role=User.Role.ADMIN)
        self.director = make_user(username="fd_dir", role=User.Role.DIRECTOR)
        self.manager = make_user(username="fd_mgr", role=User.Role.MANAGER)
        self.finance = make_user(username="fd_fin", role=User.Role.FINANCE)
        self.counsellor = make_user(username="fd_cou", role=User.Role.COUNSELLOR)
        self.receptionist = make_user(username="fd_rec", role=User.Role.RECEPTIONIST)
        self.course = make_course(name="Fee Dues Course", course_code="FD")
        self.course_b = make_course(name="Other Dues Course", course_code="OD")

    def _pay(self, admission, amount, *, key, user=None, mode=PaymentMode.CASH):
        return record_payment(
            admission=admission,
            amount=amount,
            mode=mode,
            user=user or self.admin,
            idempotency_key=key,
            external_reference="" if mode == PaymentMode.CASH else f"REF-{key}",
        )

    def test_scenario_a_unpaid_admission_included(self):
        adm = make_admission(
            course=self.course,
            agreed_fee="15000.00",
            user=self.manager,
            student_name="Unpaid Student",
            mobile="9876502001",
        )
        summary = admission_financial_summary(adm)
        self.assertEqual(summary["total_paid"], Decimal("0.00"))
        self.assertEqual(summary["outstanding"], Decimal("15000.00"))
        self.assertEqual(summary["payment_status"], AdmissionPaymentStatus.UNPAID)
        self.assertTrue(pending_fee_base_queryset().filter(pk=adm.pk).exists())

        self.client.force_login(self.admin)
        response = self.client.get(reverse("fee_dues_list"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, adm.admission_number)
        self.assertContains(response, "Unpaid")

    def test_scenario_b_partial_payment(self):
        adm = make_admission(
            course=self.course,
            agreed_fee="15000.00",
            user=self.manager,
            student_name="Partial Student",
            mobile="9876502002",
        )
        self._pay(adm, "5000.00", key="fd-b1")
        self._pay(adm, "3000.00", key="fd-b2")
        summary = admission_financial_summary(adm)
        self.assertEqual(summary["total_paid"], Decimal("8000.00"))
        self.assertEqual(summary["outstanding"], Decimal("7000.00"))
        self.assertEqual(summary["payment_status"], AdmissionPaymentStatus.PARTIALLY_PAID)
        self.assertTrue(pending_fee_base_queryset().filter(pk=adm.pk).exists())

    def test_scenario_c_fully_paid_excluded(self):
        adm = make_admission(
            course=self.course,
            agreed_fee="15000.00",
            user=self.manager,
            student_name="Paid Student",
            mobile="9876502003",
        )
        self._pay(adm, "15000.00", key="fd-c1")
        summary = admission_financial_summary(adm)
        self.assertEqual(summary["outstanding"], Decimal("0.00"))
        self.assertFalse(pending_fee_base_queryset().filter(pk=adm.pk).exists())
        self.client.force_login(self.admin)
        response = self.client.get(reverse("fee_dues_list"))
        self.assertNotContains(response, adm.admission_number)

    def test_scenario_d_zero_fee_excluded(self):
        adm = make_admission(
            course=self.course,
            agreed_fee="0.00",
            user=self.manager,
            student_name="Zero Fee Student",
            mobile="9876502004",
        )
        summary = admission_financial_summary(adm)
        self.assertEqual(summary["outstanding"], Decimal("0.00"))
        self.assertEqual(summary["payment_status"], AdmissionPaymentStatus.NO_FEE_DUE)
        self.assertFalse(pending_fee_base_queryset().filter(pk=adm.pk).exists())

    @_receipt_ready()
    def test_scenario_e_payment_reversal(self):
        adm = make_admission(
            course=self.course,
            agreed_fee="15000.00",
            user=self.manager,
            student_name="Reverse Student",
            mobile="9876502005",
        )
        pay_a = self._pay(adm, "5000.00", key="fd-e1")
        self._pay(adm, "3000.00", key="fd-e2")
        reverse_payment(payment=pay_a, user=self.director, reason="Duplicate cash entry")
        pay_a.refresh_from_db()
        self.assertEqual(pay_a.status, PaymentStatus.REVERSED)
        summary = admission_financial_summary(adm)
        self.assertEqual(summary["total_paid"], Decimal("3000.00"))
        self.assertEqual(summary["outstanding"], Decimal("12000.00"))
        receipt = Receipt.objects.filter(payment=pay_a).first()
        if receipt is not None:
            self.assertEqual(receipt.status, ReceiptStatus.VOID)
        self.assertTrue(pending_fee_base_queryset().filter(pk=adm.pk).exists())

    @_receipt_ready()
    def test_scenario_f_fully_paid_reopened(self):
        adm = make_admission(
            course=self.course,
            agreed_fee="15000.00",
            user=self.manager,
            student_name="Reopen Student",
            mobile="9876502006",
        )
        self._pay(adm, "10000.00", key="fd-f1")
        pay = self._pay(adm, "5000.00", key="fd-f2")
        self.assertFalse(pending_fee_base_queryset().filter(pk=adm.pk).exists())
        reverse_payment(payment=pay, user=self.director, reason="Correction after full pay")
        summary = admission_financial_summary(adm)
        self.assertEqual(summary["total_paid"], Decimal("10000.00"))
        self.assertEqual(summary["outstanding"], Decimal("5000.00"))
        self.assertTrue(pending_fee_base_queryset().filter(pk=adm.pk).exists())
        self.client.force_login(self.admin)
        response = self.client.get(reverse("fee_dues_list"))
        self.assertContains(response, adm.admission_number)
        self.assertContains(response, reverse("fee_followup_create", kwargs={"admission_pk": adm.pk}))

    def test_scenario_g_fee_decrease(self):
        adm = make_admission(
            course=self.course,
            agreed_fee="15000.00",
            user=self.manager,
            student_name="Decrease Student",
            mobile="9876502007",
        )
        self._pay(adm, "5000.00", key="fd-g1")
        req = create_fee_change_request(
            admission=adm,
            proposed_agreed_fee="12000.00",
            reason="Scholarship adjustment",
            user=self.counsellor,
        )
        approve_fee_change_request(request_obj=req, reviewer=self.admin)
        adm.refresh_from_db()
        self.assertEqual(adm.agreed_fee, Decimal("12000.00"))
        self.assertEqual(Payment.objects.filter(admission=adm).count(), 1)
        summary = admission_financial_summary(adm)
        self.assertEqual(summary["outstanding"], Decimal("7000.00"))
        self.assertTrue(pending_fee_base_queryset().filter(pk=adm.pk).exists())

    def test_scenario_h_fee_increase(self):
        adm = make_admission(
            course=self.course,
            agreed_fee="15000.00",
            user=self.manager,
            student_name="Increase Student",
            mobile="9876502008",
        )
        self._pay(adm, "5000.00", key="fd-h1")
        req = create_fee_change_request(
            admission=adm,
            proposed_agreed_fee="18000.00",
            reason="Course upgrade fee",
            user=self.counsellor,
        )
        approve_fee_change_request(request_obj=req, reviewer=self.admin)
        adm.refresh_from_db()
        summary = admission_financial_summary(adm)
        self.assertEqual(summary["outstanding"], Decimal("13000.00"))
        self.assertEqual(Payment.objects.filter(admission=adm).count(), 1)

    def test_scenario_i_multiple_admissions_same_person(self):
        a1 = make_admission(
            course=self.course,
            agreed_fee="10000.00",
            user=self.manager,
            student_name="Same Person",
            mobile="9876502009",
        )
        batch2 = make_batch_for_course(self.course_b, user=self.manager, mobile="9000800099")
        a2 = Admission(
            student_name="Same Person",
            mobile="9876502009",
            course=self.course_b,
            batch=batch2,
            admission_date=timezone.localdate(),
            agreed_fee=Decimal("8000.00"),
            status=AdmissionStatus.ACTIVE,
            created_by=self.manager,
            updated_by=self.manager,
        )
        a2 = save_new_admission(a2)
        summary = aggregate_pending_summary(pending_fee_base_queryset())
        self.assertEqual(summary["pending_count"], 2)
        self.client.force_login(self.admin)
        response = self.client.get(reverse("fee_dues_list"))
        self.assertContains(response, "Pending Fee Admissions")
        self.assertEqual(response.context["overall_summary"]["pending_count"], 2)
        self.assertContains(response, a1.admission_number)
        self.assertContains(response, a2.admission_number)

    @_receipt_ready()
    def test_scenario_j_multiple_payments_one_row(self):
        adm = make_admission(
            course=self.course,
            agreed_fee="20000.00",
            user=self.manager,
            student_name="Multi Pay Student",
            mobile="9876502010",
        )
        self._pay(adm, "4000.00", key="fd-j1")
        self._pay(adm, "3000.00", key="fd-j2")
        self._pay(adm, "2000.00", key="fd-j3")
        qs = pending_fee_base_queryset().filter(pk=adm.pk)
        self.assertEqual(qs.count(), 1)
        row = qs.get()
        self.assertEqual(row.annotated_total_paid, Decimal("9000.00"))
        summary = aggregate_pending_summary(qs)
        self.assertEqual(summary["pending_count"], 1)
        self.assertEqual(summary["total_paid"], Decimal("9000.00"))
        self.assertEqual(summary["total_outstanding"], Decimal("11000.00"))

    def test_scenario_k_search(self):
        adm = make_admission(
            course=self.course,
            agreed_fee="9000.00",
            user=self.manager,
            student_name="Searchable Nama",
            mobile="9876502011",
        )
        Admission.objects.filter(pk=adm.pk).update(email="searchable@example.com")
        adm.refresh_from_db()
        other = make_admission(
            course=self.course_b,
            agreed_fee="9000.00",
            user=self.manager,
            student_name="Other Nama",
            mobile="9876502012",
        )
        self.client.force_login(self.admin)
        for query in (adm.admission_number, "Searchable", "9876502011", "searchable@"):
            response = self.client.get(reverse("fee_dues_list"), {"q": query})
            self.assertContains(response, adm.admission_number)
            self.assertNotContains(response, other.admission_number)
        response = self.client.get(
            reverse("fee_dues_list"), {"q": adm.batch.batch_number}
        )
        self.assertContains(response, adm.admission_number)

    def test_scenario_l_combined_filters(self):
        a1 = make_admission(
            course=self.course,
            agreed_fee="10000.00",
            user=self.manager,
            student_name="Filter Unpaid",
            mobile="9876502013",
        )
        a2 = make_admission(
            course=self.course,
            agreed_fee="10000.00",
            user=self.manager,
            student_name="Filter Partial",
            mobile="9876502014",
        )
        self._pay(a2, "2500.00", key="fd-l1")
        a3 = make_admission(
            course=self.course_b,
            agreed_fee="10000.00",
            user=self.manager,
            student_name="Other Course",
            mobile="9876502015",
        )
        self.client.force_login(self.admin)
        response = self.client.get(
            reverse("fee_dues_list"),
            {
                "course": str(self.course.pk),
                "batch": str(a2.batch_id),
                "payment_status": AdmissionPaymentStatus.PARTIALLY_PAID,
            },
        )
        self.assertContains(response, a2.admission_number)
        self.assertNotContains(response, a1.admission_number)
        self.assertNotContains(response, a3.admission_number)

    def test_scenario_m_sorting(self):
        low = make_admission(
            course=self.course,
            agreed_fee="5000.00",
            user=self.manager,
            student_name="Low Due",
            mobile="9876502016",
        )
        high = make_admission(
            course=self.course,
            agreed_fee="20000.00",
            user=self.manager,
            student_name="High Due",
            mobile="9876502017",
        )
        qs_desc = list(
            apply_fee_dues_sort(pending_fee_base_queryset(), {"sort": "outstanding_desc"})
        )
        self.assertEqual(qs_desc[0].pk, high.pk)
        qs_asc = list(
            apply_fee_dues_sort(pending_fee_base_queryset(), {"sort": "outstanding_asc"})
        )
        self.assertEqual(qs_asc[0].pk, low.pk)
        # Deterministic tie-break on equal outstanding uses id.
        twin = make_admission(
            course=self.course,
            agreed_fee="20000.00",
            user=self.manager,
            student_name="Twin Due",
            mobile="9876502018",
        )
        ordered = list(
            apply_fee_dues_sort(
                pending_fee_base_queryset().filter(pk__in=[high.pk, twin.pk]),
                {"sort": "outstanding_desc"},
            )
        )
        self.assertEqual([o.pk for o in ordered], sorted([high.pk, twin.pk], reverse=True))

    def test_scenario_n_pagination_and_totals(self):
        created = []
        for i in range(25):
            created.append(
                make_admission(
                    course=self.course,
                    agreed_fee="1000.00",
                    user=self.manager,
                    student_name=f"Page Student {i}",
                    mobile=f"9876503{i:03d}",
                )
            )
        self.client.force_login(self.admin)
        page1 = self.client.get(reverse("fee_dues_list"), {"page_size": "10", "page": "1"})
        page2 = self.client.get(reverse("fee_dues_list"), {"page_size": "10", "page": "2"})
        self.assertEqual(page1.status_code, 200)
        self.assertEqual(page2.status_code, 200)
        self.assertEqual(page1.context["page_obj"].paginator.count, 25)
        self.assertEqual(
            page1.context["overall_summary"]["pending_count"],
            page2.context["overall_summary"]["pending_count"],
        )
        self.assertEqual(
            page1.context["filtered_summary"]["total_outstanding"],
            Decimal("25000.00"),
        )
        self.assertEqual(len(page1.context["admissions"]), 10)

    def test_scenario_o_unauthorized_access(self):
        response = self.client.get(reverse("fee_dues_list"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response["Location"])

        outsider = make_user(username="fd_outsider", role=User.Role.MANAGER)
        # Bypass choices validation to simulate a role outside the dues matrix.
        User.objects.filter(pk=outsider.pk).update(role="UNKNOWN_ROLE")
        outsider.refresh_from_db()
        self.client.force_login(outsider)
        denied = self.client.get(reverse("fee_dues_list"))
        self.assertEqual(denied.status_code, 403)
        self.assertNotContains(denied, "Total Outstanding", status_code=403)

    def test_scenario_p_view_without_collect_action(self):
        adm = make_admission(
            course=self.course,
            agreed_fee="7000.00",
            user=self.manager,
            student_name="No Collect",
            mobile="9876502019",
        )
        self.client.force_login(self.manager)
        response = self.client.get(reverse("fee_dues_list"))
        self.assertContains(response, "View Admission")
        self.assertNotContains(response, "Collect Payment")
        collect = self.client.get(reverse("collect_payment", kwargs={"admission_pk": adm.pk}))
        self.assertEqual(collect.status_code, 403)

        self.client.force_login(self.counsellor)
        response = self.client.get(reverse("fee_dues_list"))
        self.assertContains(response, adm.admission_number)
        self.assertNotContains(response, "Collect Payment")

    def test_scenario_q_collect_payment_integration(self):
        adm = make_admission(
            course=self.course,
            agreed_fee="10000.00",
            user=self.manager,
            student_name="Collect Student",
            mobile="9876502020",
        )
        self.client.force_login(self.admin)
        before = self.client.get(reverse("fee_dues_list"))
        self.assertContains(before, adm.admission_number)
        response = self.client.post(
            reverse("collect_payment", kwargs={"admission_pk": adm.pk}),
            {
                "amount": "4000.00",
                "mode": PaymentMode.CASH,
                "payment_date": timezone.localdate().isoformat(),
                "external_reference": "",
                "remarks": "",
                "idempotency_key": "fd-q-collect",
            },
        )
        self.assertEqual(response.status_code, 302)
        after = self.client.get(reverse("fee_dues_list"))
        self.assertContains(after, adm.admission_number)
        self.assertContains(after, "Partially Paid")
        summary = admission_financial_summary(adm)
        self.assertEqual(summary["outstanding"], Decimal("6000.00"))

    def test_scenario_r_inactive_course_and_batch(self):
        adm = make_admission(
            course=self.course,
            agreed_fee="6000.00",
            user=self.manager,
            student_name="Historical Student",
            mobile="9876502021",
        )
        self.course.is_active = False
        self.course.save(update_fields=["is_active"])
        batch = adm.batch
        batch.status = BatchStatus.COMPLETED
        batch.save(update_fields=["status"])
        self.assertTrue(pending_fee_base_queryset().filter(pk=adm.pk).exists())
        self.client.force_login(self.admin)
        response = self.client.get(
            reverse("fee_dues_list"),
            {"course": str(self.course.pk), "batch": str(batch.pk)},
        )
        self.assertContains(response, adm.admission_number)
        self.assertContains(response, "(inactive)")

    def test_scenario_s_empty_state(self):
        self.client.force_login(self.admin)
        response = self.client.get(reverse("fee_dues_list"))
        self.assertContains(response, "No pending fee admissions")
        self.assertEqual(response.context["overall_summary"]["pending_count"], 0)
        self.assertEqual(
            response.context["overall_summary"]["total_outstanding"], Decimal("0.00")
        )
        self.assertNotContains(response, "demo")

    def test_scenario_t_unscheduled_no_overdue(self):
        adm = make_admission(
            course=self.course,
            agreed_fee="5500.00",
            user=self.manager,
            student_name="Unscheduled Student",
            mobile="9876502022",
        )
        self.client.force_login(self.admin)
        response = self.client.get(reverse("fee_dues_list"))
        self.assertContains(response, adm.admission_number)
        # B2.5 always shows Confirmed Overdue cards; amount must be zero for
        # unscheduled-only admissions (no operational due date).
        self.assertEqual(
            response.context["dues_summary"].confirmed_overdue, Decimal("0.00")
        )
        row = next(a for a in response.context["admissions"] if a.pk == adm.pk)
        self.assertEqual(row.due_breakdown.confirmed_overdue, Decimal("0.00"))
        self.assertEqual(row.due_breakdown.unscheduled_outstanding, Decimal("5500.00"))

    def test_scenario_u_summary_reconciliation(self):
        make_admission(
            course=self.course,
            agreed_fee="15000.00",
            user=self.manager,
            student_name="Sum A",
            mobile="9876502023",
        )
        b = make_admission(
            course=self.course,
            agreed_fee="10000.00",
            user=self.manager,
            student_name="Sum B",
            mobile="9876502024",
        )
        self._pay(b, "2500.00", key="fd-u1")
        summary = aggregate_pending_summary(pending_fee_base_queryset())
        self.assertEqual(summary["pending_count"], 2)
        self.assertEqual(
            summary["total_agreed"] - summary["total_paid"],
            summary["total_outstanding"],
        )
        self.assertEqual(summary["total_outstanding"], Decimal("22500.00"))

    def test_scenario_v_batch_transfer_keeps_payment_batch(self):
        adm = make_admission(
            course=self.course,
            agreed_fee="12000.00",
            user=self.manager,
            student_name="Transfer Student",
            mobile="9876502025",
        )
        pay = self._pay(adm, "3000.00", key="fd-v1")
        original_batch_id = adm.batch_id
        self.assertEqual(pay.batch_at_payment_id, original_batch_id)
        new_batch = make_batch_for_course(
            self.course, user=self.manager, mobile="9000800088"
        )
        adm.batch = new_batch
        adm.updated_by = self.manager
        adm.save()
        pay.refresh_from_db()
        self.assertEqual(pay.batch_at_payment_id, original_batch_id)
        row = pending_fee_base_queryset().get(pk=adm.pk)
        self.assertEqual(row.batch_id, new_batch.pk)
        self.client.force_login(self.admin)
        response = self.client.get(reverse("fee_dues_list"))
        self.assertContains(response, new_batch.batch_number)

    def test_scenario_w_tampered_query_params(self):
        adm = make_admission(
            course=self.course,
            agreed_fee="4000.00",
            user=self.manager,
            student_name="Safe Params",
            mobile="9876502026",
        )
        self.client.force_login(self.admin)
        response = self.client.get(
            reverse("fee_dues_list"),
            {
                "course": "not-a-number",
                "batch": "999999",
                "payment_status": "HACKED",
                "sort": "drop_table",
                "page": "abc",
                "page_size": "999",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, adm.admission_number)
        self.assertEqual(response.context["filters"]["sort"], "outstanding_desc")
        self.assertEqual(response.context["filters"]["page_size"], 20)
        self.assertEqual(response.context["filters"]["course"], "")
        self.assertEqual(response.context["filters"]["batch"], "")

    def test_scenario_x_integrity_and_cancelled_exceptions(self):
        negative = make_admission(
            course=self.course,
            agreed_fee="1000.00",
            user=self.manager,
            student_name="Negative Balance",
            mobile="9876502027",
        )
        self._pay(negative, "1000.00", key="fd-x1")
        Admission.objects.filter(pk=negative.pk).update(agreed_fee=Decimal("500.00"))
        negative.refresh_from_db()
        self.assertLess(outstanding_balance(negative), Decimal("0.00"))
        self.assertFalse(pending_fee_base_queryset().filter(pk=negative.pk).exists())
        self.assertTrue(integrity_exception_queryset().filter(pk=negative.pk).exists())

        cancelled = make_admission(
            course=self.course,
            agreed_fee="8000.00",
            user=self.manager,
            student_name="Cancelled Outstanding",
            mobile="9876502028",
        )
        Admission.objects.filter(pk=cancelled.pk).update(status=AdmissionStatus.CANCELLED)
        self.assertFalse(pending_fee_base_queryset().filter(pk=cancelled.pk).exists())
        self.assertTrue(
            cancelled_with_outstanding_queryset().filter(pk=cancelled.pk).exists()
        )

        self.client.force_login(self.admin)
        response = self.client.get(reverse("fee_dues_list"))
        self.assertContains(response, "Financial integrity review required")
        self.assertNotContains(response, negative.admission_number)
        self.assertNotContains(response, cancelled.admission_number)

    def test_sidebar_visibility_for_authorized_roles(self):
        self.client.force_login(self.admin)
        html = self.client.get(reverse("dashboard")).content.decode()
        self.assertIn('data-nav="fee_dues"', html)
        self.assertIn(reverse("fee_dues_list"), html)

        self.client.force_login(self.receptionist)
        html = self.client.get(reverse("dashboard")).content.decode()
        self.assertIn('data-nav="fee_dues"', html)

    def test_fee_dues_nav_active_state(self):
        self.client.force_login(self.admin)
        html = self.client.get(reverse("fee_dues_list")).content.decode()
        self.assertIn('data-nav="fee_dues"', html)
        self.assertIn('aria-current="page"', html)
        self.assertIn("is-active", html)

    def test_query_efficiency_no_n_plus_one_payments(self):
        for i in range(5):
            adm = make_admission(
                course=self.course,
                agreed_fee="5000.00",
                user=self.manager,
                student_name=f"Eff Student {i}",
                mobile=f"9876504{i:03d}",
            )
            self._pay(adm, "1000.00", key=f"fd-eff-{i}")
        self.client.force_login(self.admin)
        # B2.5 adds portfolio due aggregation + aging + per-page due breakdowns.
        # B3.4 adds one constant PENDING reopen-review lookup (not N+1).
        # B3.5 adds constant workspace metric counts (active FU / missed / closure / reopen).
        # Budget is constant vs payment/admission row count for this fixture size.
        with self.assertNumQueries(71):
            response = self.client.get(reverse("fee_dues_list"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context["admissions"]), 5)
        for admission in response.context["admissions"]:
            self.assertEqual(admission.finance["total_paid"], Decimal("1000.00"))
