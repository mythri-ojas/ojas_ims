/* Desktop sidebar preference and branding fallback only. Do not store records or credentials here. */
(function () {
    var STORAGE_KEY = "ojasims.ui.sidebarCollapsed";
    var desktopQuery = window.matchMedia("(min-width: 992px)");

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

    function readCollapsed() {
        try {
            return window.localStorage.getItem(STORAGE_KEY) === "1";
        } catch (error) {
            return false;
        }
    }

    function writeCollapsed(collapsed) {
        try {
            window.localStorage.setItem(STORAGE_KEY, collapsed ? "1" : "0");
        } catch (error) {
            return;
        }
    }

    onReady(function () {
        bindBrandLogoFallback();

        var sidebar = document.getElementById("appSidebar");
        var toggle = document.getElementById("sidebarToggle");
        if (!sidebar || !toggle || !window.bootstrap) {
            return;
        }

        var root = document.documentElement;
        var tooltips = [];

        function disposeTooltips() {
            tooltips.forEach(function (tooltip) {
                tooltip.dispose();
            });
            tooltips = [];
        }

        function syncTooltips() {
            disposeTooltips();
            if (!desktopQuery.matches || !root.classList.contains("sidebar-collapsed")) {
                return;
            }
            var triggers = sidebar.querySelectorAll("[data-sidebar-tooltip]");
            Array.prototype.forEach.call(triggers, function (trigger) {
                var label = trigger.getAttribute("data-sidebar-tooltip");
                if (!label) {
                    return;
                }
                tooltips.push(new window.bootstrap.Tooltip(trigger, {
                    title: label,
                    placement: "right",
                    trigger: "hover focus",
                    container: "body",
                    fallbackPlacements: ["right"]
                }));
            });
        }

        function clearStuckOffcanvas() {
            document.querySelectorAll(".offcanvas-backdrop").forEach(function (backdrop) {
                backdrop.remove();
            });
            document.body.style.removeProperty("overflow");
            document.body.style.removeProperty("padding-right");
            document.body.classList.remove("modal-open");
        }

        function setDesktopState(collapsed) {
            root.classList.toggle("sidebar-collapsed", collapsed);
            toggle.setAttribute("aria-expanded", collapsed ? "false" : "true");
            toggle.setAttribute("aria-label", collapsed ? "Expand sidebar" : "Collapse sidebar");
            syncTooltips();
        }

        function setMobileState(open) {
            root.classList.remove("sidebar-collapsed");
            toggle.setAttribute("aria-expanded", open ? "true" : "false");
            toggle.setAttribute("aria-label", open ? "Close menu" : "Open menu");
            disposeTooltips();
        }

        function releaseMobileNav() {
            var instance = window.bootstrap.Offcanvas.getInstance(sidebar);
            if (instance) {
                instance.hide();
            }
            clearStuckOffcanvas();
        }

        function syncMode() {
            if (desktopQuery.matches) {
                releaseMobileNav();
                setDesktopState(readCollapsed());
                return;
            }
            setMobileState(sidebar.classList.contains("show"));
        }

        toggle.addEventListener("click", function () {
            if (desktopQuery.matches) {
                var nextCollapsed = !root.classList.contains("sidebar-collapsed");
                setDesktopState(nextCollapsed);
                writeCollapsed(nextCollapsed);
                return;
            }
            window.bootstrap.Offcanvas.getOrCreateInstance(sidebar).toggle();
        });

        sidebar.addEventListener("show.bs.offcanvas", function () {
            if (!desktopQuery.matches) {
                setMobileState(true);
            }
        });

        sidebar.addEventListener("hidden.bs.offcanvas", function () {
            clearStuckOffcanvas();
            if (desktopQuery.matches) {
                setDesktopState(readCollapsed());
                return;
            }
            setMobileState(false);
            if (document.contains(toggle)) {
                toggle.focus();
            }
        });

        sidebar.querySelectorAll("a.sidebar-link").forEach(function (link) {
            link.addEventListener("click", function () {
                if (desktopQuery.matches) {
                    return;
                }
                var instance = window.bootstrap.Offcanvas.getInstance(sidebar);
                if (instance) {
                    instance.hide();
                }
            });
        });

        if (typeof desktopQuery.addEventListener === "function") {
            desktopQuery.addEventListener("change", syncMode);
        } else if (typeof desktopQuery.addListener === "function") {
            desktopQuery.addListener(syncMode);
        }

        syncMode();
    });
})();
