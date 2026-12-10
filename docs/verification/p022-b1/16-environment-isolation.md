# P022-B1 Evidence — UAT environment isolation

**File:** `16-environment-isolation.md`  
**Status:** PASS  
**Phase:** P022-B1 / B1A  
**Baseline HEAD:** `74223e4ec904b95ebe2605587ebc2c3f89572db6`  
**Parent:** `2b36e319fef81d0269c3616b28a28a61c4d459c3`  
**Human review:** PENDING HUMAN REVIEW  
**Production:** NOT AUTHORIZED

## Summary

Uses `config.settings.uat` / `.uat/` disposable SQLite+media; no Neon. Scripts: `_browser_verify.py`, `_orm_verify.py`.

## Notes

- Do not treat technical PASS as business sign-off.
- Unrelated preserved PNGs: `docs/verification/p021-ba/pdf-pages/long_receipt_p1.png`, `void_receipt_p1.png`.
