(function () {
  "use strict";

  var form = document.getElementById("feeScheduleForm");
  if (!form) {
    return;
  }

  var outstanding = parseFloat(form.getAttribute("data-outstanding") || "0") || 0;
  var today = form.getAttribute("data-business-today") || "";
  var tbody = document.getElementById("installmentRows");
  var totalEl = document.getElementById("totalScheduledDisplay");
  var unscheduledEl = document.getElementById("unscheduledDisplay");
  var addBtn = document.getElementById("addInstallmentBtn");
  var emptyTemplate = document.getElementById("installmentEmptyForm");
  var totalFormsInput = form.querySelector('[name$="-TOTAL_FORMS"]');

  function formatInr(value) {
    var n = Number(value);
    if (!isFinite(n)) {
      n = 0;
    }
    return "₹" + n.toLocaleString("en-IN", {
      minimumFractionDigits: 2,
      maximumFractionDigits: 2,
    });
  }

  function visibleRows() {
    return Array.prototype.slice.call(tbody.querySelectorAll("tr.installment-row")).filter(function (row) {
      var del = row.querySelector('input[name$="-DELETE"]');
      return !(del && (del.value === "on" || del.value === "true" || del.checked));
    });
  }

  function resequence() {
    visibleRows().forEach(function (row, index) {
      var seq = row.querySelector('input[name$="-sequence"]');
      if (seq) {
        seq.value = String(index + 1);
      }
    });
  }

  function refreshPastReasonVisibility(row) {
    var due = row.querySelector(".installment-due-date");
    var reason = row.querySelector(".installment-past-reason");
    if (!due || !reason) {
      return;
    }
    var needsReason = Boolean(today && due.value && due.value < today);
    reason.closest("td").classList.toggle("opacity-50", !needsReason);
    reason.setAttribute("aria-required", needsReason ? "true" : "false");
  }

  function recalcTotals() {
    var total = 0;
    visibleRows().forEach(function (row) {
      var amountInput = row.querySelector(".installment-amount");
      var amount = amountInput ? parseFloat(amountInput.value) : 0;
      if (isFinite(amount)) {
        total += amount;
      }
      refreshPastReasonVisibility(row);
    });
    if (totalEl) {
      totalEl.textContent = formatInr(total);
    }
    if (unscheduledEl) {
      unscheduledEl.textContent = formatInr(Math.max(outstanding - total, 0));
    }
  }

  function markDeleted(row) {
    var del = row.querySelector('input[name$="-DELETE"]');
    if (del) {
      del.value = "on";
      if ("checked" in del) {
        del.checked = true;
      }
    }
    row.classList.add("d-none");
    resequence();
    recalcTotals();
  }

  tbody.addEventListener("click", function (event) {
    var btn = event.target.closest(".js-remove-installment");
    if (!btn) {
      return;
    }
    var row = btn.closest("tr.installment-row");
    if (!row) {
      return;
    }
    if (visibleRows().length <= 1) {
      return;
    }
    markDeleted(row);
  });

  tbody.addEventListener("input", function (event) {
    if (
      event.target.classList.contains("installment-amount") ||
      event.target.classList.contains("installment-due-date")
    ) {
      recalcTotals();
    }
  });

  tbody.addEventListener("change", function (event) {
    if (event.target.classList.contains("installment-due-date")) {
      recalcTotals();
    }
  });

  if (addBtn && emptyTemplate && totalFormsInput) {
    addBtn.addEventListener("click", function () {
      var index = parseInt(totalFormsInput.value, 10) || 0;
      var nextSeq = visibleRows().length + 1;
      var html = emptyTemplate.innerHTML
        .replace(/__prefix__/g, String(index))
        .replace(/__seq__/g, String(nextSeq));
      tbody.insertAdjacentHTML("beforeend", html);
      totalFormsInput.value = String(index + 1);
      recalcTotals();
    });
  }

  form.addEventListener("submit", function () {
    var btn = document.getElementById("saveDraftBtn");
    if (btn) {
      btn.disabled = true;
      btn.textContent = "Saving…";
    }
  });

  recalcTotals();
})();
