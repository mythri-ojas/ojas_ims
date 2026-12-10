# Design System

The approved palette below is loaded by the shared layout. P003 added the global stylesheets and local fonts. P004 paints the sidebar, topbar, and content shell with those tokens. P005 places the official company logo in the authenticated shell through a reusable branding include. P006 applies the same tokens and branding to a dedicated authentication layout. The prototype in `docs/reference/frontend_v2/css/style.css` uses an indigo palette (`#3156d5`, `#0d213f`). Do not copy that palette.

## Implementation (P003)

Styles load from `templates/layouts/base.html` in this order, after Bootstrap 5.3.3 and Bootstrap Icons:

1. `static/css/design-tokens.css` — `--ojas-*` tokens and the Bootstrap 5.3 variable bridge.
2. `static/css/typography.css` — `@font-face` rules and the type scale.
3. `static/css/base.css` — existing shell layout.
4. `static/css/components.css` — buttons, forms, cards, tables, alerts, badges, modals, and reusable classes.
5. `static/css/responsive.css` — content width, KPI grid, stacked action groups, reduced motion.

The login template does not extend the base layout, so it does not load these files yet.

### Fonts

| Family | Files | License |
| --- | --- | --- |
| Inter, variable weight 400–700 | `static/fonts/inter/Inter-Variable-latin.woff2`, `Inter-Variable-latin-ext.woff2` | SIL OFL 1.1, `static/fonts/inter/OFL.txt`. Copyright 2020 The Inter Project Authors. |
| Plus Jakarta Sans, variable weight 500–800 | `static/fonts/plus-jakarta-sans/PlusJakartaSans-Variable-latin.woff2`, `PlusJakartaSans-Variable-latin-ext.woff2` | SIL OFL 1.1, `static/fonts/plus-jakarta-sans/OFL.txt`. Copyright 2020 The Plus Jakarta Sans Project Authors. |

Source: the Latin and Latin-extended subsets served by Google Fonts (Inter v20, Plus Jakarta Sans v12). `font-display: swap` is set. Cyrillic, Greek, and Vietnamese subsets were not included. If a glyph is missing, the stack falls through to `system-ui`, Segoe UI, Arial, then `sans-serif`. The rupee sign is in the Latin-ext file.

Brand green `#86AE62` is about 2.55:1 on white, so it is not used for text or small controls. Text links use `--ojas-primary-hover` (`#11666D`, about 6.68:1 on white). White text on the primary teal button is about 4.89:1, which meets WCAG 2.2 AA for normal text.

### Reusable classes

| Class | Use |
| --- | --- |
| `.ojas-brand` | 24px, weight 800 |
| `.ojas-page-title` | 24px, 28px from 768px, weight 700 |
| `.ojas-section-title` | 20px, weight 600 |
| `.ojas-card-title` | 16px, weight 600 |
| `.ojas-page-description` | 13px muted text |
| `.ojas-kpi-card`, `.ojas-kpi-value` | Surface card and 26–32px tabular value |
| `.ojas-content-card` | Bordered surface with the small shadow |
| `.ojas-status` plus `--success`, `--warning`, `--danger`, `--info`, `--neutral` | Label with a mark and text. The element text is required. |
| `.ojas-form-section` | Grouped fields with a bottom border |
| `.ojas-required` | Appends an asterisk |
| `.ojas-field-error` | Error text in the danger color |
| `.ojas-table-wrap` | Horizontal scroll for wide tables |
| `.ojas-empty` | Empty state panel |
| `.ojas-actions` | Wrapping button row; full width under 576px |
| `.ojas-money`, `.ojas-col-money` | Tabular numerals; money columns align right |
| `.ojas-money--positive`, `--pending`, `--overdue` | Color plus a visible word such as Paid, Pending, or Overdue |
| `.ojas-loading` | Spinner plus the word “Loading” |
| `.ojas-content` | Caps width at 1440px |
| `.ojas-kpi-grid` | 1, 2, 3, 4, then 6 columns at 375, 768, 1024, and 1440px |

Existing headings pick up the same scale: `h1`/`h4` as page titles, `h2`/`h3` as KPI figures, `h5` as section titles, `h6` as card titles. Indian rupee formatting stays in Django.

## Brand

Application name: **OjasIMS**. Full name: Ojas Institute Management System. Legal identity: Mythri Ojas Technologies Private Limited. Short company name: Mythri Ojas. Shell centre label: Anantapuramu (B1 remains open). Release label: Release 1.

### Official logo assets (P005)

| Asset | Path | Notes |
| --- | --- | --- |
| Original | `static/images/branding/mythri-ojas-logo.jpg` | JPEG, 2000×2000, 1:1, ~521 KB. Midnight Navy field, white lettering, teal/blue/green symbol. **Do not overwrite.** |
| UI derivative | `static/images/branding/mythri-ojas-logo-256.jpg` | Same lockup, 256×256 JPEG (~10 KB). Used in the shell. Generated with Windows System.Drawing; original untouched. |
| Product favicon | `static/images/branding/ojasims-favicon.svg` | Text-based **OJ** on Midnight Navy. Not a crop of the company logo. |

### Centralized configuration

`common/branding.py` holds the immutable branding map (`get_branding()`). Templates read it through `apps/core/templatetags/branding.py` (`get_branding`, `branding_mark`). No Django settings change and no branding app. Future Institute Settings can replace the logo path in one place.

### Reusable component

`templates/includes/branding.html`, rendered by `{% branding_mark variant="…" %}`.

| Variant | Use |
| --- | --- |
| `sidebar` | Expanded/offcanvas shell: 72px logo tile, product name, collapsed **OJ** mark |
| `topbar` | Compact mobile product text only |
| `auth` | Login branding panel: logo, product name, full application name |
| `text` | Text identity for future documents |
| `logo` | Logo image plus text fallback for future receipts/reports |

### Shell presentation

- **Expanded desktop / mobile offcanvas:** Official logo at ~4.5rem with `object-fit: contain` on a Midnight Navy tile. Product name **OjasIMS** beside it. Company subtitle stays available to assistive tech but is not duplicated visually while the logo loads (the lockup already contains the company name).
- **Collapsed desktop:** Full logo is clipped; compact **OJ** mark remains. Link accessible name: “OjasIMS home”.
- **Mobile topbar:** Compact **OjasIMS** text. No full company logo (avoids duplication with the offcanvas).
- **Fallback:** `static/js/app-shell.js` listens for logo `error`, adds `is-logo-fallback`, hides the broken image, and reveals **OjasIMS** plus **Mythri Ojas Technologies**. Layout remains usable.
- **Favicon / titles:** SVG product favicon in `base.html`. Page titles keep the existing `Page | OjasIMS` pattern.

Usage rules:

- Informative standalone logos use `alt="Mythri Ojas Technologies"`. Sidebar logo uses empty `alt` because the parent link already names the destination.
- Keep the intrinsic 1:1 ratio. Never stretch, distort, recolor, crop, or strip the navy field.
- Do not invent a second company symbol. Collapsed chrome uses the product initials **OJ** only.
- Later surfaces: receipts, reports, and certificates after approval. Reuse `branding_mark`. Login uses the `auth` variant.

There is no separate “institute logo”. Do not generate one.

## Theme

Light content area, midnight-navy sidebar, teal primary actions. Centralize every color in the tokens below. Templates must use variables or Bootstrap classes that are mapped to those variables.

```css
:root {
    /* Brand Identity */
    --ojas-brand-navy: #071B36;
    --ojas-brand-teal: #167D83;
    --ojas-brand-blue: #225B78;
    --ojas-brand-green: #86AE62;

    /* Primary Actions */
    --ojas-primary: #167D83;
    --ojas-primary-hover: #11666D;
    --ojas-primary-light: #E7F3F2;
    --ojas-secondary: #225B78;

    /* Navigation */
    --ojas-sidebar: #071B36;
    --ojas-sidebar-hover: #132D48;
    --ojas-sidebar-active: #167D83;
    --ojas-sidebar-text: #CBD5E1;

    /* Application Surfaces */
    --ojas-background: #F5F8FB;
    --ojas-surface: #FFFFFF;
    --ojas-border: #E2E8F0;

    /* Text */
    --ojas-text-primary: #172B42;
    --ojas-text-secondary: #475569;
    --ojas-text-muted: #64748B;

    /* Semantic Colors */
    --ojas-success: #15803D;
    --ojas-success-light: #F0FDF4;
    --ojas-warning: #B45309;
    --ojas-warning-light: #FFFBEB;
    --ojas-danger: #DC2626;
    --ojas-danger-light: #FEF2F2;
    --ojas-info: #0369A1;
    --ojas-info-light: #F0F9FF;

    /* Typography */
    --ojas-font-heading: 'Plus Jakarta Sans', system-ui, 'Segoe UI', Arial, sans-serif;
    --ojas-font-body: 'Inter', system-ui, 'Segoe UI', Arial, sans-serif;

    /* Component Styling */
    --ojas-radius-sm: 6px;
    --ojas-radius-md: 10px;
    --ojas-radius-lg: 14px;
    --ojas-shadow-sm: 0 2px 8px rgba(7, 27, 54, 0.05);
    --ojas-shadow-md: 0 6px 20px rgba(7, 27, 54, 0.08);
}
```

Map Bootstrap primary to `--ojas-primary` when the stylesheet is introduced. Do not add purple, indigo, or gold as dominant colors. Shadows stay subtle. Spacing follows a 4px scale.

Semantic meaning, always with a text label:

| Meaning | Color | Examples |
| --- | --- | --- |
| Success | Green | Saved payment, fully paid |
| Pending | Amber | Follow-up due, approval waiting |
| Error or overdue | Red | Validation error, overdue follow-up |
| Information | Blue | Neutral status notes |
| Inactive | Gray | Inactive course or closed record |

Contrast for text and controls must meet WCAG 2.2 AA. Navy sidebar text uses `--ojas-sidebar-text`, not low-contrast gray on navy.

## Typography

| Role | Font | Weight | Size |
| --- | --- | --- | --- |
| Application branding | Plus Jakarta Sans | 800 | 22–26px |
| Page headings | Plus Jakarta Sans | 700 | 24–28px |
| Section headings | Plus Jakarta Sans | 600 | 18–20px |
| Card headings | Plus Jakarta Sans | 600 | 15–16px |
| Navigation | Inter | 500–600 | 14px |
| Body | Inter | 400 | 14px |
| Form labels | Inter | 500–600 | 13–14px |
| Inputs | Inter | 400 | 14–16px |
| Tables | Inter | 400–500 | 13–14px |
| Secondary text | Inter | 400 | 12–13px |
| KPI values | Plus Jakarta Sans | 600–700 | 26–32px |

Inter and Plus Jakarta Sans are already hosted locally and loaded by the base layout. The files, licenses, and `font-display: swap` rules are in the P003 implementation section above. The fallback stack remains `system-ui`, Segoe UI, Arial, then `sans-serif`. The prototype names Inter but does not ship the font file. Do not download another copy.

Financial figures use `font-variant-numeric: tabular-nums` and Indian grouping, for example `₹1,25,000.00`, right-aligned in tables.

## Layout and components

- Sidebar and topbar from the shared layout. Breadcrumb under the topbar title.
- Page header: title, one-line description, primary action.
- KPI cards on a responsive grid, not a fixed six-column row on small screens.
- Buttons: primary teal, secondary outline, danger only for destructive actions.
- Forms: visible labels, helper text, error text tied to the field. Stack to one column on narrow viewports.
- Tables: header contrast, row hover, horizontal scroll contained in `.table-responsive`.
- Filters sit above the table and keep their values in the query string.
- Status shown as text plus a badge.
- Pagination using the existing `common.pagination` helper (10 rows).
- Modals for short create and follow-up flows; full pages for long forms.
- Empty state with an explanation and the next action. Error alerts from Django messages.
- Printable receipts (P016-B3/B4): A5 portrait Student Copy; white paper; original logo; navy/teal accents; `static/css/receipt.css` + ReportLab PDF. Approved contact block (C32). VOID watermark + banner on voided receipts. No GSTIN/CIN/PAN/signature. Not a GST tax invoice.
- Payment reverse (P016-B4/B4A): warning alert when an ISSUED MOT exists; financial preview uses existing `ojas-content-card` / status tokens; Bootstrap `col-lg-6` stacks below tablet. Wide payment-history tables scroll inside the card; `.app-content` uses `overflow-x: clip` to prevent page-level horizontal scroll.

## Responsive requirements

Support phones, tablets, laptops, and large monitors. Verify 320, 375, 390, 768, 1024, 1440, and 1920 CSS pixels.

Desktop navigation is a persistent sidebar that can collapse. Below 992px, the same sidebar becomes a Bootstrap offcanvas. Do not stack a second copy of the navigation above the page.

Avoid page-level horizontal scroll, overlapping regions, clipped inputs, and actions that sit outside the reachable area. Targets need to be comfortable to tap. Modals must remain usable at 320px.

## Application shell (P004)

The shell is the existing `templates/layouts/base.html`. It includes `includes/sidebar.html` and `includes/topbar.html`. There is no second base layout.

Styles still load in this order, after Bootstrap 5.3.3 and Bootstrap Icons:

1. `static/css/design-tokens.css`
2. `static/css/typography.css`
3. `static/css/base.css` — sidebar, offcanvas, topbar, content padding, and profile menu.
4. `static/css/components.css`
5. `static/css/responsive.css`

`static/js/app-shell.js` loads after the Bootstrap bundle and before `{% block extra_js %}`. It only toggles layout. A short script in the document head reads the desktop collapse preference before the first paint. If storage is unavailable, the sidebar stays expanded.

| Token | Value |
| --- | --- |
| `--ojas-sidebar-width` | 256px |
| `--ojas-sidebar-width-collapsed` | 76px |
| `--ojas-topbar-height` | 64px |
| Desktop breakpoint | 992px, the same as Bootstrap `lg` |

Below 992px the sidebar is one Bootstrap offcanvas, with a topbar menu button, a close button, a backdrop, Escape to close, and focus returned to the menu button. At 992px and above the same element is a sticky sidebar. Resizing from an open offcanvas to desktop removes the backdrop and restores body scrolling. The desktop toggle stores only `1` or `0` under `ojasims.ui.sidebarCollapsed`.

Navigation is Dashboard, Enquiry, and Admissions, using the existing named URLs. The active item uses `aria-current="page"`, a heavier weight, and the teal active fill. Child enquiry routes stay on Enquiry. The shell does not hide links by role; enquiry permissions stay in the views.

`{% block breadcrumbs %}` defaults to `includes/breadcrumbs.html`, which maps the known named routes. A module can replace that block. Unknown routes show `page_title`, or “OjasIMS” when that is missing.

Django messages render once, above `{% block content %}`, with the P003 alert styles. Errors and warnings use `role="alert"`. Success and information use `role="status"`. Enquiry templates no longer render a second copy. Field validation errors stay on the forms.

The profile menu shows the signed-in user’s name, initials, and role label. Logout remains a POST form to the existing logout URL, with the CSRF token. There is no profile or settings link.

The brand area uses `{% branding_mark %}`. Expanded and offcanvas views show the official logo derivative plus **OjasIMS**. Collapsed desktop shows **OJ**. The mobile topbar shows compact product text.

Content padding is 12px below 576px, 16px from 576px, 20px from 768px, and 24px from 992px. The main column uses `min-width: 0` so wide tables stay in their existing responsive wrappers.

Accessibility pieces in the shell: a skip link, `main` landmark, navigation landmark, visible focus, 44px controls for the menu button and navigation rows, and the reduced-motion rules already in `responsive.css`.

## Authentication layout (P006)

Login uses `templates/layouts/auth_base.html`, not the authenticated shell. It loads design tokens, typography, components, responsive utilities, Bootstrap 5.3.3, Bootstrap Icons, `static/css/auth.css`, and `static/js/auth.js`. It does **not** load `base.css` or `app-shell.js`, and it never renders the sidebar, topbar, profile menu, or logout controls.

`templates/registration/login.html` extends the auth layout. Django’s stock `AuthenticationForm` field names (`username`, `password`), CSRF, POST login URL, session behavior, and redirects stay unchanged.

| Concern | Implementation |
| --- | --- |
| Desktop (≥992px) | Split screen: ~45% Midnight Navy branding panel, ~55% white form panel |
| Tablet / mobile | Stacked: compact navy branding header, then form |
| Branding | `{% branding_mark variant="auth" %}` with logo derivative, OjasIMS, full name |
| Typography | Product name ~28–36px / 800; “Welcome back” ~28–32px / 700; labels 14px / 600; inputs 16px; Inter for form text |
| Form | Visible labels, required markers, `autocomplete` attributes, field errors, non-field `role="alert"` |
| Password | Masked by default; `type="button"` show/hide toggle with accessible name |
| Submit | Full-width primary Sign in; optional loading state that still posts normally; works without JS |
| Footer | Dynamic `{% now "Y" %}`, company legal name, OjasIMS, Release 1 from branding config |
| Assistance | “Need assistance? Contact your administrator.” No fake contact details or reset/register links |
| Fallback | `auth.js` logo `error` handler mirrors the shell fallback |

Authentication styles are scoped under `.auth-*` so they do not restyle the authenticated application shell.

## Operations dashboard (P007)

`apps/core/templates/core/dashboard.html` uses existing page-title, KPI, content-card, status, table-wrap, and empty-state classes.

| Piece | Behavior |
| --- | --- |
| Header | `ojas-page-title` “Operations Dashboard” plus short description |
| KPI grid | `.ojas-kpi-grid`: 1 / 2 / 3 / 3 / 6 columns at 320, 375, 768, 1024, 1440 |
| KPI cards | `.ojas-kpi-card` with icon, title, tabular value, optional link; unavailable cards use an em dash and reason text |
| Tables | `.ojas-table-wrap` for horizontal scroll; status via `.ojas-status` with visible text |
| Empty / unavailable | `.ojas-empty` panels for missing admissions, batches, finance, and action centre |

Functional definitions live in `docs/DASHBOARD_SPECIFICATION.md`. Do not invent KPI values for unimplemented modules.

## New Enquiry form (P008)

Create stays a Bootstrap modal on `enquiry_list.html`. Field markup lives in `enquiries/includes/enquiry_create_fields.html`. Helper script: `static/js/enquiry-form.js`.

| Piece | Behavior |
| --- | --- |
| Entry | Primary Ocean Teal button with `bi-plus-lg`, gated by `can_manage_enquiries` |
| Dialog | `.ojas-enquiry-modal` / `.ojas-enquiry-modal__dialog` (~880px max), scrollable body |
| Sections | `.ojas-form-section` with `__title` and `__hint` for Student, Course, Enquiry, Follow-up |
| Required | `.ojas-required` appends a red asterisk; labels remain visible |
| Errors | `.is-invalid` on controls plus `.ojas-field-error` text (`role="alert"`) |
| Actions | Cancel dismisses; Save Enquiry uses primary button with check icon and busy label |
| Responsive | Two columns from `md` up; single column and stacked footer actions on small screens |

Do not add prototype-only fields (email, qualification, multi-course, preferred timings) until B2 is approved. Spec: `docs/ENQUIRY_MANAGEMENT_SPECIFICATION.md`.

## Enquiry listing (P009)

`enquiry_list.html` uses the shell plus shared KPI, content-card, table, status, empty-state, and filter patterns.

| Piece | Behavior |
| --- | --- |
| Header | `ojas-page-title` “Enquiry Management” with supporting description and New Enquiry action |
| Summary | `.ojas-kpi-grid` with four clickable overall cards |
| Filters | `.ojas-enquiry-filters` GET form: search, status, course, date range, sort, page size |
| Table | `.ojas-table-wrap` with `.ojas-status` labels and action buttons |
| Empty | `.ojas-empty` for no records and no matches |
| Pagination | Previous/next with preserved query string |

Preferred timing controls are not rendered while B2 is open.

## Enquiry follow-ups (P010)

`enquiry_followup_list.html` and the enhanced detail modal reuse KPI cards, content cards, filters, tables, status chips, and empty states.

| Piece | Behavior |
| --- | --- |
| Header | Follow-ups title with links to enquiry list and due-now |
| Summary | Three clickable cards: Today, Overdue, Upcoming (local-date buckets) |
| Filters | GET form: search, category, status, course, assignee, next-follow-up date range, page size |
| Table | Scheduled date/time, remarks preview, assignee, View / Record actions |
| Modal | Sectioned Record Follow-up dialog with student summary, conversation, next schedule |
| History | Compact table on detail, newest first |

No new sidebar item. Semantic overdue styling uses `.ojas-status--danger` plus the word “Overdue”.

## Current UI versus this standard

| Surface | After P010 |
| --- | --- |
| `templates/layouts/base.html` | Design stylesheets, skip link, shell, favicon, and `app-shell.js` with logo fallback. |
| `templates/layouts/auth_base.html` | Auth-only layout with tokens, typography, components, `auth.css`, `auth.js`. |
| `static/css/base.css` | Midnight Navy sidebar, 256px or 76px, offcanvas below 992px, 64px topbar, logo tile and compact mark. |
| `static/css/auth.css` | Login split/stacked layout, form controls, password toggle, submit loading. |
| `templates/includes/branding.html` | Shared branding variants including `auth`. |
| `templates/includes/sidebar.html` | Official logo branding, three named links, active state, centre label, Release 1. |
| `templates/includes/topbar.html` | Menu button, compact product brand, account menu with POST logout. |
| `templates/registration/login.html` | Premium responsive login using auth layout and branding. |
| `core/dashboard.html` | Operations dashboard with six KPIs, enquiry tables, and unavailable states for admissions/batches/finance. |
| New Enquiry modal | Sectioned create form with design-system validation, course select, and modal helpers. |
| Enquiry listing | Summary cards, filter toolbar, sortable/paginated table, empty states. |
| Enquiry follow-ups | Today/Overdue/Upcoming workspace, due-now filter, record modal, history. |
| Course Master | Summary cards, name search, active/inactive filter, Add Course modal, edit page. |
| Faculty Master | Summary cards, search/filters, course expertise checkboxes, Add/Edit Faculty pages, activate/deactivate. |
| Batch Management | Summary cards, filters, Start New Batch form with eligible-faculty select, status actions, immutable batch numbers. |
| Admission Management | Summary cards, filters, New/Edit/Detail forms, enquiry convert entry, Director cancel, immutable `ADM-YYYY-####`. |
| Logo files | Original preserved; 256px derivative used in UI; SVG product favicon added. |
| Prototype | Indigo theme and browser storage. Reference only. |
