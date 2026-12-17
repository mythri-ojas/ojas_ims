# UI, UX, and Responsive Behavior

Build a modern enterprise SaaS interface that institute staff can operate without training on developer tools. Visual tokens, logo, and type are in `03-branding-design-system` and `docs/DESIGN_SYSTEM.md`.

## Layout

- Extend `templates/layouts/base.html`. Do not invent a second page shell.
- Keep one sidebar, one topbar, breadcrumbs, and a page header with a short title and primary action.
- Desktop: persistent or collapsible sidebar. Mobile: Bootstrap offcanvas (or an equivalent that stays keyboard accessible).
- Use Bootstrap 5 and Bootstrap Icons. Do not add Tailwind or a component framework.
- JavaScript gives feedback and interaction only. Server code decides permissions, totals, and saved state.

## Components

Reuse the same patterns for KPI cards, buttons, fields, tables, filters, status badges, pagination, modals, empty states, errors, and alerts. Monetary columns are right-aligned with Indian grouping (`₹1,25,000.00`) and tabular numerals.

Status needs text or an icon as well as color: green success, amber pending, red error or overdue, blue information, gray inactive.

## Responsive and accessible

Check 320, 375, 390, 768, 1024, 1440, and 1920 px. Forms stack. Wide tables scroll inside a container, not the whole page. Touch targets stay usable. Modals trap focus and can be closed from the keyboard.

Follow WCAG 2.2 AA: labels on inputs, visible focus, sufficient contrast, and no information conveyed by color alone.

```html
<div class="table-responsive">
  <table class="table align-middle">...</table>
</div>
```

Do not copy the prototype’s indigo (`#3156d5`) theme. That prototype is interaction reference only.
