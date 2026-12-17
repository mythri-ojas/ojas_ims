# Testing

Every feature change adds or updates automated tests. A change is not done because the page looks right.

## How to run

`pytest.ini` sets `DJANGO_SETTINGS_MODULE=config.settings.test`, which uses in-memory SQLite. Run pytest from the project root. Do not point tests at Neon or production.

Do not claim tests passed unless this session actually ran them and the command exited successfully. Paste the command and the outcome. Manual browser checks are reported separately.

## Cover

- Valid and invalid form input
- Anonymous users redirected to login
- Allowed and forbidden roles
- Database constraints and duplicates
- Related writes that must succeed or roll back together
- Financial totals that stay consistent after a payment, reversal, or rejected edit

Follow the existing enquiry tests in `apps/enquiries/tests/` for factories, client login, and permission cases.

```python
def test_finance_cannot_create_enquiry(self):
    self.client.force_login(self.finance_user)
    response = self.client.post(reverse("enquiry_create"), data)
    self.assertEqual(response.status_code, 403)
```

Responsive and accessibility checks are manual until a browser suite is approved. Record the viewports exercised in the task report.

## Risk-based verification

When the owner authorizes risk-based verification, reuse valid prior evidence, prefer targeted tests, and avoid repeating unchanged successful scenarios. Deferred or skipped checks must not be marked PASS. Always set `DJANGO_SETTINGS_MODULE` to `config.settings.test` for regression so `config.settings.uat` cannot leak into the suite.
