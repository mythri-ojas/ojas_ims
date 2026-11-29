/* Login page helpers only. Do not store credentials outside the form. */
(function () {
    function onReady(callback) {
        if (document.readyState === "loading") {
            document.addEventListener("DOMContentLoaded", callback, { once: true });
            return;
        }
        callback();
    }

    function activateLogoFallback(logo) {
        var root = logo.closest("[data-ojas-branding]");
        if (!root) {
            logo.hidden = true;
            return;
        }
        root.classList.add("is-logo-fallback");
        logo.hidden = true;
        logo.removeAttribute("src");
        var fallback = root.querySelector(".ojas-branding-fallback");
        if (fallback) {
            fallback.hidden = false;
        }
    }

    function bindBrandLogoFallback() {
        var logos = document.querySelectorAll("[data-ojas-brand-logo]");
        Array.prototype.forEach.call(logos, function (logo) {
            if (logo.dataset.ojasBrandBound === "1") {
                return;
            }
            logo.dataset.ojasBrandBound = "1";
            logo.addEventListener("error", function () {
                activateLogoFallback(logo);
            });
            if (logo.complete && logo.naturalWidth === 0) {
                activateLogoFallback(logo);
            }
        });
    }

    function bindPasswordToggle() {
        var toggle = document.getElementById("passwordVisibilityToggle");
        var input = document.getElementById("id_password");
        if (!toggle || !input) {
            return;
        }

        toggle.addEventListener("click", function () {
            var show = input.getAttribute("type") === "password";
            input.setAttribute("type", show ? "text" : "password");
            toggle.setAttribute("aria-label", show ? "Hide password" : "Show password");
            toggle.setAttribute("aria-pressed", show ? "true" : "false");
            var icon = toggle.querySelector(".bi");
            if (icon) {
                icon.classList.toggle("bi-eye", !show);
                icon.classList.toggle("bi-eye-slash", show);
            }
        });
    }

    function bindSubmitLoading() {
        var form = document.getElementById("loginForm");
        var button = document.getElementById("loginSubmit");
        if (!form || !button) {
            return;
        }

        form.addEventListener("submit", function (event) {
            if (event.defaultPrevented) {
                return;
            }
            if (typeof form.checkValidity === "function" && !form.checkValidity()) {
                return;
            }
            button.classList.add("is-loading");
            button.setAttribute("aria-busy", "true");
            button.disabled = true;
        });

        window.addEventListener("pageshow", function (event) {
            if (!event.persisted && performance.getEntriesByType) {
                var nav = performance.getEntriesByType("navigation")[0];
                if (nav && nav.type === "back_forward") {
                    button.classList.remove("is-loading");
                    button.removeAttribute("aria-busy");
                    button.disabled = false;
                }
            }
            if (event.persisted) {
                button.classList.remove("is-loading");
                button.removeAttribute("aria-busy");
                button.disabled = false;
            }
        });
    }

    onReady(function () {
        bindBrandLogoFallback();
        bindPasswordToggle();
        bindSubmitLoading();
    });
})();
