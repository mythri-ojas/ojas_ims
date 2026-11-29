# Development Roadmap

Release 1 proceeds one approved feature at a time. A row in this list is a sequence, not permission to build it. Business rules marked pending in `DECISION_LOG.md` block the feature that depends on them.

## Sequence

| # | Feature | Depends on | Notes |
| --- | --- | --- | --- |
| 1 | Project foundation and architecture | — | P001 wrote rules and docs. P002 verified them, reviewed boundaries, and passed the isolated test suite. No feature code was added. |
| 2 | Responsive application layout | 1 | Shell, offcanvas, breadcrumbs, page header. No new business modules. |
| 3 | Branding and logo | 2 | Tokens, type, existing logo file. Text fallback. |
| 4 | Authentication and login experience | 2, 3 | Restyle login. Keep Django auth. No new user model. |
| 5 | Enquiry management | 4 | Backend exists. UI alignment and any field changes need approval. |
| 6 | Enquiry follow-up | 5 | History model exists. Keep it server-side. |
| 7 | Course master | 4 | Model exists. Staff UI and whether a fee belongs on the course are undecided. |
| 8 | Faculty master | 7 | No model. P002 recommends a future `faculty` app, still waiting on approval. Do not create it inside the layout task. |
| 9 | Batch creation and management | 7, 8 | Empty app. Number format is not approved. |
| 10 | Student registration | 7 | P002 recommends keeping students inside `admissions` unless a shared person record is approved. |
| 11 | Direct admission | 9, 10 | Empty admissions app. |
| 12 | Enquiry-to-admission conversion | 6, 11 | Today, Converted is only an enquiry status. |
| 13 | Initial fee collection | 11 | No finance models. |
| 14 | Admission listing and details | 11 | Placeholder page exists. |
| 15 | Outstanding dues | 13 | Derived from agreed fee and payments. |
| 16 | Subsequent payments | 13, 15 | Append-only payments. |
| 17 | Receipt generation and printing | 13 | Number format and legal text are not approved. |
| 18 | Fee modification approval | 13 | README states a rule; workflow is not specified in code. |
| 19 | Institute expenses | 4 | No model. |
| 20 | Faculty salary and revenue sharing | 8, 9, 19 | Percentages are not approved. |
| 21 | Revenue dashboard | 13, 19, 20 | Prototype screen exists. Do not label a partial figure as profit. |
| 22 | Operations dashboard | 5, 9, 14 | Current dashboard is a partial enquiry view. |
| 23 | User management and permissions | 4 | Admin can edit users. No in-app user UI. |
| 24 | Audit logging | 5 onward | Empty app. Add when a feature has a defined audit event. |
| 25 | Automated testing | Each feature | Required in the same change as the feature. |
| 26 | Responsive and accessibility testing | 2 onward | Manual viewports listed in `DESIGN_SYSTEM.md`. |
| 27 | Production deployment | Prior features accepted | Do not deploy from a feature task. |

Certificates are an installed empty app. Implement them only after a separate approval that names the certificate fields and who may issue them.

## Suggested next task

**Responsive application layout and branding shell** (roadmap items 2 and 3 together, because the logo and tokens belong in the shell).

That task should:

- Add the design tokens and the existing logo to the shared layout and login page.
- Replace the stacked mobile sidebar with an accessible offcanvas.
- Leave enquiry, course, and admission behavior unchanged.
- Add or adjust tests only where markup contracts are already tested.
- Stop before course fees, faculty, batches, or admissions.

Do not start numbering, payments, or conversion until the pending decisions in `DECISION_LOG.md` are answered.
