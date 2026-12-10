# PDF fonts for official receipts (P016-B3)

## Files

| File | Role |
| --- | --- |
| `FreeSans.ttf` | Regular face for ReportLab receipt PDFs |
| `FreeSansBold.ttf` | Bold face for ReportLab receipt PDFs |
| `FreeFont-COPYING.txt` | GNU GPL v3 licence text shipped with GNU FreeFont |

## Provenance

Source package: **GNU FreeFont** TrueType release **`freefont-ttf-20120503`**  
Upstream distribution: `https://ftp.gnu.org/gnu/freefont/freefont-ttf-20120503.zip`  
Selected faces: `FreeSans.ttf`, `FreeSansBold.ttf`.

These fonts are used because existing project web fonts (Inter / Plus Jakarta Sans) are WOFF2 and are not registered directly by ReportLab. Browser typography is unchanged.

## Licensing and embedding

GNU FreeFont is distributed under the **GNU General Public Licence version 3**. The FreeFont project’s standard **Font Exception** permits embedding the fonts into documents (including PDFs) without requiring those documents to be released under the GPL. The full GPL text is retained in `FreeFont-COPYING.txt` for redistribution compliance.

## Capabilities verified in P016-B3 / B3A

- Indian rupee sign (₹)
- Digits, Latin English text, common punctuation
- Embedded subset fonts in generated A5 PDFs

## Character limitations

FreeSans covers a broad Latin repertoire suitable for English institute records. Full coverage of all Unicode scripts is not claimed. Unsupported glyphs must not be silently treated as successful rendering of student or course identity; prefer validated English-oriented names in R1.

Do not replace these files with recolored or proprietary fonts without a new approval.
