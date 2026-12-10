/**
 * New Enquiry modal helpers: double-submit guard and validation focus.
 * Persistence stays on the Django POST workflow.
 */
(function () {
    "use strict";

    function firstInvalidControl(form) {
        return form.querySelector(".is-invalid, [aria-invalid='true']");
    }

    function bindCreateForm(form) {
        if (!form || form.dataset.ojasBound === "1") {
            return;
        }
        form.dataset.ojasBound = "1";

        var submitBtn = form.querySelector("[data-ojas-enquiry-submit]");
        var label = form.querySelector("[data-ojas-enquiry-submit-label]");
        var defaultLabel = label ? label.textContent : "Save Enquiry";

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
                var first = form.querySelector(
                    "input:not([type='hidden']), select, textarea"
                );
                if (first && typeof first.focus === "function") {
                    first.focus();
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
                var trigger = document.getElementById("openNewEnquiryBtn");
                if (trigger && typeof trigger.focus === "function") {
                    trigger.focus();
                }
            });
        }
    }

    function init() {
        document
            .querySelectorAll("form[data-ojas-enquiry-create]")
            .forEach(bindCreateForm);
    }

    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", init);
    } else {
        init();
    }
})();
