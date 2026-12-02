# P017-B1 / B1A Fee Dues verification

Synthetic preview only. No real student data. Accepted under **P017-B1A**.

## Environment

- Throwaway SQLite `ojas_ims_preview_p017b1.sqlite3` (removed after verification)
- Preview settings `config.settings._preview_p017b1` (removed after verification)
- Server `127.0.0.1:8765`
- Users: `p017b1_admin` / `p017b1_manager` (removed with DB)

## Screenshots

| File | Viewport | Notes |
| --- | --- | --- |
| `fee-dues-320.png` | 320 | Stacked summary cards |
| `fee-dues-offcanvas-320.png` | 320 | Fee Dues active in offcanvas |
| `fee-dues-375.png` | 375 | Two-column cards |
| `fee-dues-390.png` | 390 | Two-column cards |
| `fee-dues-768.png` | 768 | Filters + cards |
| `fee-dues-1024.png` | 1024 | Sidebar + active Fee Dues |
| `fee-dues-1440.png` | 1440 | Desktop listing workspace |
| `fee-dues-1920.png` | 1920 | Wide desktop |

## Checks performed

- Dedicated Fee Dues sidebar item with wallet icon and active highlighting
- Summary cards: Total Agreed Fees, Total Valid Paid, Total Outstanding, Pending Fee Admissions
- Reconciliation in preview seed: ₹66,000 − ₹8,000 = ₹58,000; Pending Fee Admissions = 20
- Search / filters / sort / page size present
- View Admission and Collect Payment actions for Admin
- Mobile offcanvas navigation
- No page-level horizontal overflow at 320 and 1920 (`scrollWidth == clientWidth`)
