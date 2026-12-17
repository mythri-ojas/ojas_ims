# Branding and Design System

Use the official Mythri Ojas logo and the tokens in `docs/DESIGN_SYSTEM.md`. Do not invent a logo or a second palette.

## Logo

- File on disk: `static/images/branding/mythri-ojas-logo.jpg`
- Do not stretch, crop, recolor, or strip the background. Set `alt="Mythri Ojas Technologies"`.
- If the file is missing, show the text “OjasIMS”. Do not generate a substitute mark.
- Planned surfaces: login, sidebar, mobile nav, receipts, reports, and certificates after certificates are approved.

## Tokens

Define colors, type, radius, and shadow once as `--ojas-*` custom properties. Map Bootstrap’s primary color to `--ojas-primary` (`#167D83`). Do not put one-off hex colors in templates.

- Navy sidebar `#071B36`, teal actions `#167D83`, blue `#225B78`, green accent `#86AE62`
- Page background `#F5F8FB`, surfaces white, borders `#E2E8F0`
- Text `#172B42` / `#475569` / `#64748B`
- Avoid dominant purple, indigo, gold, and decorative gradients

## Type

- Headings: Plus Jakarta Sans. Body: Inter. Fallbacks: `system-ui`, Segoe UI, Arial, sans-serif.
- Prefer locally hosted licensed WOFF2 with `font-display: swap`.
- Brand 800, page titles 700, section and card titles 600, navigation and labels 500–600, body 400.
- Body 14px, page titles 24–28px, KPI values 26–32px. Use `font-variant-numeric: tabular-nums` for money.
