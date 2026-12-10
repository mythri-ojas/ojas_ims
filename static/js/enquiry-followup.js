/**
 * Record Follow-up modal helpers: double-submit guard and focus.
 * Persistence stays on the Django POST workflow.
 */
(function () {
    "use strict";

    function firstInvalidControl(form) {
        return form.querySelector(".is-invalid, [aria-invalid='true']");
    }

    function bindFollowupForm(form) {
        if (!form || form.dataset.ojasBound === "1") {
            return;
        }
        form.dataset.ojasBound = "1";

        var submitBtn = form.querySelector("[data-ojas-followup-submit]");
        var label = form.querySelector("[data-ojas-followup-submit-label]");
        var defaultLabel = label ? label.textContent : "Save Follow-up";

        form.addEventListener("submit", function () {
            if (!submitBtn || submitBtn.disabled) {
                return;
            }
            submitBtn.disabled = true;
            submitBtn.setAttribute("aria-busy", "true");
            if (label) {
                label.textContent = "Saving…";
            }
        });

        var modal = form.closest(".modal");
        if (modal) {
            modal.addEventListener("shown.bs.modal", function () {
                var invalid = firstInvalidControl(form);
                if (invalid && typeof invalid.focus === "function") {
                    invalid.focus();
                    return;
                }
                var remarks = form.querySelector("textarea");
                if (remarks && typeof remarks.focus === "function") {
                    remarks.focus();
                }
            });

            modal.addEventListener("hidden.bs.modal", function () {
                if (submitBtn) {
                    submitBtn.disabled = false;
                    submitBtn.removeAttribute("aria-busy");
                }
                if (label) {
                    label.textContent = defaultLabel;
                }
                var trigger = document.getElementById("openFollowupBtn");
                if (trigger && typeof trigger.focus === "function") {
                    trigger.focus();
                }
            });
        }
    }

    document.addEventListener("DOMContentLoaded", function () {
        document
            .querySelectorAll("[data-ojas-followup-form]")
            .forEach(bindFollowupForm);
    });
})();
